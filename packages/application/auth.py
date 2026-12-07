"""Local opaque-session identity provider and password management."""

from __future__ import annotations

import hashlib
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

from domain.errors import Forbidden, RateLimited, Unauthenticated, ValidationFailed
from domain.models import Principal
from domain.permissions import permissions_for
from domain.ports import PasswordHasher, RateLimiter, UnitOfWorkFactory

MIN_PASSWORD_LENGTH = 12
_GENERIC_LOGIN_ERROR = "Սխալ օգտանուն կամ գաղտնաբառ։"


def token_digest(token: str) -> bytes:
    return hashlib.sha256(token.encode("utf-8")).digest()


def generate_session_token() -> str:
    return secrets.token_urlsafe(32)  # 256 bits of entropy


def generate_temporary_password() -> str:
    return secrets.token_urlsafe(12)


def validate_new_password(password: str, *, username: str) -> None:
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValidationFailed(f"Գաղտնաբառը պետք է լինի առնվազն {MIN_PASSWORD_LENGTH} նիշ։", code="weak_password")
    if password.strip().lower() == username.strip().lower():
        raise ValidationFailed("Գաղտնաբառը չպետք է համընկնի օգտանվան հետ։", code="weak_password")


@dataclass(frozen=True, slots=True)
class IssuedSession:
    token: str
    expires_at: datetime
    must_change_password: bool


class LocalSessionAuth:
    """Implements IdentityProvider plus login/logout/password operations."""

    def __init__(
        self,
        uow: UnitOfWorkFactory,
        hasher: PasswordHasher,
        limiter: RateLimiter,
        *,
        session_ttl_seconds: int,
        rate_per_account: int,
        rate_per_client: int,
    ) -> None:
        self.uow = uow
        self.hasher = hasher
        self.limiter = limiter
        self.ttl = session_ttl_seconds
        self.rate_per_account = rate_per_account
        self.rate_per_client = rate_per_client
        self._dummy_hash = hasher.hash(secrets.token_urlsafe(16))

    # ------------------------------------------------------------------ login
    def login(self, username: str, password: str, *, workspace_id: UUID | None, client_key: str) -> IssuedSession:
        account_key = hashlib.sha256(username.strip().lower().encode()).hexdigest()[:32]
        allowed_account = self.limiter.hit(f"login:acct:{account_key}", limit=self.rate_per_account, window_seconds=60)
        allowed_client = self.limiter.hit(f"login:client:{client_key}", limit=self.rate_per_client, window_seconds=60)
        if not (allowed_account and allowed_client):
            raise RateLimited()

        with self.uow() as uow:
            user = uow.users.get_by_username(username)
            if user is None:
                self.hasher.verify(self._dummy_hash, password)  # equalize timing
                uow.audit.add("auth.login", "denied", details={"reason": "credentials"})
                uow.commit()
                raise Unauthenticated(_GENERIC_LOGIN_ERROR, code="invalid_credentials")
            ok = self.hasher.verify(user.password_hash, password)
            if not ok or not user.is_active:
                uow.audit.add("auth.login", "denied", actor_id=user.id, details={"reason": "credentials"})
                uow.commit()
                raise Unauthenticated(_GENERIC_LOGIN_ERROR, code="invalid_credentials")
            memberships = uow.memberships.list_for_user(user.id)
            if workspace_id is not None:
                membership = next((m for m in memberships if m.workspace_id == workspace_id), None)
            elif len(memberships) == 1:
                membership = memberships[0]
            else:
                membership = None
            if membership is None:
                uow.audit.add("auth.login", "denied", actor_id=user.id, details={"reason": "workspace"})
                uow.commit()
                raise Unauthenticated(_GENERIC_LOGIN_ERROR, code="invalid_credentials")
            if self.hasher.needs_rehash(user.password_hash):
                uow.users.update(user.id, password_hash=self.hasher.hash(password))
            token = generate_session_token()
            expires = datetime.now(UTC) + timedelta(seconds=self.ttl)
            uow.sessions.create(user.id, membership.workspace_id, token_digest(token), expires, client_key)
            uow.audit.add("auth.login", "ok", workspace_id=membership.workspace_id, actor_id=user.id)
            uow.commit()
            return IssuedSession(token=token, expires_at=expires, must_change_password=user.must_change_password)

    # ------------------------------------------------------------------ per request
    def authenticate(self, bearer_token: str) -> Principal:
        principal, _ = self.authenticate_with_expiry(bearer_token)
        return principal

    def authenticate_with_expiry(self, bearer_token: str) -> tuple[Principal, datetime]:
        if not bearer_token or len(bearer_token) > 200:
            raise Unauthenticated()
        with self.uow() as uow:
            session = uow.sessions.get_by_digest(token_digest(bearer_token))
            now = datetime.now(UTC)
            if session is None or session.revoked_at is not None or session.expires_at <= now:
                raise Unauthenticated("Նիստը ավարտվել է։ Մուտք գործեք կրկին։", code="session_expired")
            user = uow.users.get(session.user_id)
            if user is None or not user.is_active:
                raise Unauthenticated("Նիստը ավարտվել է։ Մուտք գործեք կրկին։", code="session_expired")
            membership = uow.memberships.get(session.workspace_id, user.id)
            if membership is None:
                raise Unauthenticated("Նիստը ավարտվել է։ Մուտք գործեք կրկին։", code="session_expired")
            principal = Principal(
                user_id=user.id,
                username=user.username,
                workspace_id=session.workspace_id,
                role=membership.role,
                permissions=permissions_for(membership.role),
                session_id=session.id,
                must_change_password=user.must_change_password,
            )
            return principal, session.expires_at

    def logout(self, principal: Principal) -> None:
        with self.uow() as uow:
            uow.sessions.revoke(principal.session_id)
            uow.audit.add("auth.logout", "ok", workspace_id=principal.workspace_id, actor_id=principal.user_id)
            uow.commit()

    def change_password(self, principal: Principal, current_password: str, new_password: str) -> None:
        validate_new_password(new_password, username=principal.username)
        with self.uow() as uow:
            user = uow.users.get(principal.user_id)
            if user is None or not self.hasher.verify(user.password_hash, current_password):
                raise Forbidden("Ընթացիկ գաղտնաբառը սխալ է։", code="invalid_credentials")
            if self.hasher.verify(user.password_hash, new_password):
                raise ValidationFailed("Նոր գաղտնաբառը պետք է տարբերվի նախորդից։", code="weak_password")
            uow.users.update(user.id, password_hash=self.hasher.hash(new_password), must_change_password=False)
            uow.sessions.revoke_all_for_user(user.id)  # every session must re-authenticate
            uow.audit.add("auth.password_change", "ok", workspace_id=principal.workspace_id, actor_id=user.id)
            uow.commit()
