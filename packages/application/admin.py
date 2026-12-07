"""Workspace administration: users, knowledge bases, grants, bootstrap."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from application.auth import generate_temporary_password, validate_new_password
from application.authorization import readable_kb_ids, require
from domain.errors import Conflict, NotFound, ValidationFailed
from domain.models import Principal
from domain.permissions import Permission, Role
from domain.ports import PasswordHasher, UnitOfWorkFactory
from domain.records import GrantRecord, KnowledgeBaseRecord, MembershipRecord, UserRecord


@dataclass(frozen=True, slots=True)
class UserWithRole:
    user: UserRecord
    role: Role


class AdminService:
    def __init__(self, uow: UnitOfWorkFactory, hasher: PasswordHasher) -> None:
        self.uow = uow
        self.hasher = hasher

    # ------------------------------------------------------------------ bootstrap
    def bootstrap_manager(
        self, *, workspace_name: str, username: str, password: str, storage_quota_bytes: int
    ) -> tuple[UUID, UUID]:
        """Create the first workspace and manager exactly once."""
        validate_new_password(password, username=username)
        with self.uow() as uow:
            if uow.workspaces.count() > 0:
                raise Conflict("Bootstrap has already been completed.", code="already_bootstrapped")
            ws = uow.workspaces.create(workspace_name, storage_quota_bytes)
            user = uow.users.create(username, None, self.hasher.hash(password), must_change_password=False)
            uow.memberships.add(ws.id, user.id, Role.MANAGER)
            uow.audit.add("bootstrap.manager", "ok", workspace_id=ws.id, actor_id=user.id)
            uow.commit()
            return ws.id, user.id

    def operator_reset_password(self, username: str, new_password: str) -> None:
        validate_new_password(new_password, username=username)
        with self.uow() as uow:
            user = uow.users.get_by_username(username)
            if user is None:
                raise NotFound("User not found.")
            uow.users.update(user.id, password_hash=self.hasher.hash(new_password), must_change_password=True)
            uow.sessions.revoke_all_for_user(user.id)
            uow.audit.add("operator.password_reset", "ok", actor_id=None, object_type="user", object_id=user.id)
            uow.commit()

    # ------------------------------------------------------------------ users
    def list_users(self, principal: Principal, offset: int = 0, limit: int = 100) -> list[UserWithRole]:
        require(principal, Permission.USER_MANAGE)
        with self.uow() as uow:
            rows = uow.users.list_in_workspace(principal.workspace_id, offset, min(limit, 200))
            return [UserWithRole(u, m.role) for u, m in rows]

    def create_user(
        self, principal: Principal, username: str, email: str | None, role: Role
    ) -> tuple[UserWithRole, str]:
        require(principal, Permission.USER_MANAGE)
        temp = generate_temporary_password()
        with self.uow() as uow:
            if uow.users.get_by_username(username) is not None:
                raise Conflict("Այս օգտանունն արդեն զբաղված է։", code="username_taken")
            user = uow.users.create(username, email, self.hasher.hash(temp), must_change_password=True)
            uow.memberships.add(principal.workspace_id, user.id, role)
            uow.audit.add(
                "user.create",
                "ok",
                workspace_id=principal.workspace_id,
                actor_id=principal.user_id,
                object_type="user",
                object_id=user.id,
                details={"role": role.value},
            )
            uow.commit()
            return UserWithRole(user, role), temp

    def update_user(
        self,
        principal: Principal,
        user_id: UUID,
        *,
        is_active: bool | None,
        role: Role | None,
        reset_password: bool,
    ) -> tuple[UserWithRole, str | None]:
        require(principal, Permission.USER_MANAGE)
        temp: str | None = None
        with self.uow() as uow:
            membership = uow.memberships.get(principal.workspace_id, user_id)
            user = uow.users.get(user_id) if membership else None
            if membership is None or user is None:
                raise NotFound("Օգտատերը չի գտնվել։")
            if user_id == principal.user_id and (is_active is False or (role and role is not Role.MANAGER)):
                raise ValidationFailed("Չեք կարող անջատել կամ իջեցնել ձեր սեփական հաշիվը։", code="self_lockout")
            access_changed = False
            if is_active is not None and is_active != user.is_active:
                uow.users.update(user_id, is_active=is_active)
                if not is_active:
                    uow.sessions.revoke_all_for_user(user_id)
                access_changed = True
            if role is not None and role is not membership.role:
                uow.memberships.set_role(principal.workspace_id, user_id, role)
                uow.sessions.revoke_all_for_user(user_id)
                access_changed = True
            if reset_password:
                temp = generate_temporary_password()
                uow.users.update(user_id, password_hash=self.hasher.hash(temp), must_change_password=True)
                uow.sessions.revoke_all_for_user(user_id)
            if access_changed:
                uow.workspaces.bump_revision(principal.workspace_id)
            uow.audit.add(
                "user.update",
                "ok",
                workspace_id=principal.workspace_id,
                actor_id=principal.user_id,
                object_type="user",
                object_id=user_id,
                details={"is_active": is_active, "role": role.value if role else None, "reset": reset_password},
            )
            uow.commit()
            updated = uow.users.get(user_id)
            new_membership = uow.memberships.get(principal.workspace_id, user_id)
            assert updated is not None and new_membership is not None
            return UserWithRole(updated, new_membership.role), temp

    # ------------------------------------------------------------------ knowledge bases
    def list_readable_kbs(self, principal: Principal) -> list[KnowledgeBaseRecord]:
        with self.uow() as uow:
            if principal.can(Permission.KB_MANAGE):
                return uow.kbs.list(principal.workspace_id, None)  # managers also see archived KBs
            return uow.kbs.list(principal.workspace_id, readable_kb_ids(uow, principal))

    def create_kb(self, principal: Principal, title: str, description: str) -> KnowledgeBaseRecord:
        require(principal, Permission.KB_MANAGE)
        with self.uow() as uow:
            existing = [k for k in uow.kbs.list(principal.workspace_id, None) if k.title == title.strip()]
            if existing:
                raise Conflict("Այս անունով բազա արդեն կա։", code="kb_title_taken")
            kb = uow.kbs.create(principal.workspace_id, title, description)
            uow.audit.add(
                "kb.create",
                "ok",
                workspace_id=principal.workspace_id,
                actor_id=principal.user_id,
                object_type="kb",
                object_id=kb.id,
            )
            uow.commit()
            return kb

    def update_kb(
        self, principal: Principal, kb_id: UUID, *, title: str | None, description: str | None, status: str | None
    ) -> KnowledgeBaseRecord:
        require(principal, Permission.KB_MANAGE)
        with self.uow() as uow:
            kb = uow.kbs.get(principal.workspace_id, kb_id)
            if kb is None:
                raise NotFound("Գիտելիքների բազան չի գտնվել։")
            uow.kbs.update(principal.workspace_id, kb_id, title=title, description=description, status=status)
            if status is not None and status != kb.status:
                uow.workspaces.bump_revision(principal.workspace_id)
            uow.audit.add(
                "kb.update",
                "ok",
                workspace_id=principal.workspace_id,
                actor_id=principal.user_id,
                object_type="kb",
                object_id=kb_id,
                details={"status": status},
            )
            uow.commit()
            updated = uow.kbs.get(principal.workspace_id, kb_id)
            assert updated is not None
            return updated

    # ------------------------------------------------------------------ grants
    def _member_and_kb(self, uow, principal: Principal, kb_id: UUID, user_id: UUID) -> MembershipRecord:  # type: ignore[no-untyped-def]
        if uow.kbs.get(principal.workspace_id, kb_id) is None:
            raise NotFound("Գիտելիքների բազան չի գտնվել։")
        membership = uow.memberships.get(principal.workspace_id, user_id)
        if membership is None:
            raise NotFound("Օգտատերը չի գտնվել։")
        return membership  # type: ignore[no-any-return]

    def list_grants(self, principal: Principal, kb_id: UUID) -> list[GrantRecord]:
        require(principal, Permission.GRANT_MANAGE)
        with self.uow() as uow:
            if uow.kbs.get(principal.workspace_id, kb_id) is None:
                raise NotFound("Գիտելիքների բազան չի գտնվել։")
            return uow.grants.list_for_kb(principal.workspace_id, kb_id)

    def grant(self, principal: Principal, kb_id: UUID, user_id: UUID, permission: str = "read") -> GrantRecord:
        require(principal, Permission.GRANT_MANAGE)
        with self.uow() as uow:
            self._member_and_kb(uow, principal, kb_id, user_id)
            created = uow.grants.upsert(principal.workspace_id, kb_id, user_id, permission, principal.user_id)
            if created:
                uow.workspaces.bump_revision(principal.workspace_id)
            uow.audit.add(
                "grant.put",
                "ok",
                workspace_id=principal.workspace_id,
                actor_id=principal.user_id,
                object_type="kb",
                object_id=kb_id,
                details={"user_id": str(user_id)},
            )
            uow.commit()
            grant = next(g for g in uow.grants.list_for_kb(principal.workspace_id, kb_id) if g.user_id == user_id)
            return grant

    def revoke(self, principal: Principal, kb_id: UUID, user_id: UUID) -> None:
        require(principal, Permission.GRANT_MANAGE)
        with self.uow() as uow:
            self._member_and_kb(uow, principal, kb_id, user_id)
            if not uow.grants.delete(principal.workspace_id, kb_id, user_id):
                raise NotFound("Թույլտվությունը չի գտնվել։")
            uow.workspaces.bump_revision(principal.workspace_id)
            uow.audit.add(
                "grant.delete",
                "ok",
                workspace_id=principal.workspace_id,
                actor_id=principal.user_id,
                object_type="kb",
                object_id=kb_id,
                details={"user_id": str(user_id)},
            )
            uow.commit()
