"""Auth, current principal, users, knowledge bases and grants."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Query, Request, Response
from starlette.concurrency import run_in_threadpool

from api.deps import ContainerDep, PrincipalDep, client_key
from api.mappers import kb_out, user_out
from contracts.v1 import (
    ChangePasswordRequest,
    GrantOut,
    GrantRequest,
    KnowledgeBaseCreate,
    KnowledgeBaseOut,
    KnowledgeBaseUpdate,
    LoginRequest,
    LoginResponse,
    MeResponse,
    UserCreate,
    UserCreated,
    UserOut,
    UserUpdate,
    UserUpdated,
)
from domain.permissions import Role

router = APIRouter(prefix="/api/v1")


@router.post("/auth/login", response_model=LoginResponse)
async def login(body: LoginRequest, request: Request, c: ContainerDep) -> LoginResponse:
    issued = await run_in_threadpool(
        c.auth.login, body.username, body.password, workspace_id=body.workspace_id, client_key=client_key(request)
    )
    return LoginResponse(
        token=issued.token, expires_at=issued.expires_at, must_change_password=issued.must_change_password
    )


@router.post("/auth/logout", status_code=204)
def logout(principal: PrincipalDep, c: ContainerDep) -> Response:
    c.auth.logout(principal)
    return Response(status_code=204)


@router.post("/auth/password", status_code=204)
def change_password(body: ChangePasswordRequest, principal: PrincipalDep, c: ContainerDep) -> Response:
    c.auth.change_password(principal, body.current_password, body.new_password)
    return Response(status_code=204)


@router.get("/me", response_model=MeResponse)
def me(request: Request, principal: PrincipalDep, c: ContainerDep) -> MeResponse:
    with c.uow() as uow:
        ws = uow.workspaces.get(principal.workspace_id)
    s = c.settings
    return MeResponse(
        user_id=principal.user_id,
        username=principal.username,
        workspace_id=principal.workspace_id,
        workspace_name=ws.name if ws else "",
        role=principal.role.value,
        permissions=sorted(p.value for p in principal.permissions),
        must_change_password=principal.must_change_password,
        session_expires_at=request.state.session_expires_at,
        limits={
            "max_upload_mib": s.max_upload_mib,
            "max_document_pages": s.max_document_pages,
            "max_upload_batch_files": s.max_upload_batch_files,
            "max_question_characters": s.max_question_characters,
        },
    )


# ----------------------------------------------------------------------------- users


@router.get("/users", response_model=list[UserOut])
def list_users(
    principal: PrincipalDep, c: ContainerDep, offset: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=200)
) -> list[UserOut]:
    return [user_out(u.user, u.role) for u in c.admin.list_users(principal, offset, limit)]


@router.post("/users", response_model=UserCreated, status_code=201)
def create_user(body: UserCreate, principal: PrincipalDep, c: ContainerDep) -> UserCreated:
    created, temp = c.admin.create_user(principal, body.username, body.email, Role(body.role))
    return UserCreated(user=user_out(created.user, created.role), temporary_password=temp)


@router.patch("/users/{user_id}", response_model=UserUpdated)
def update_user(user_id: UUID, body: UserUpdate, principal: PrincipalDep, c: ContainerDep) -> UserUpdated:
    updated, temp = c.admin.update_user(
        principal,
        user_id,
        is_active=body.is_active,
        role=Role(body.role) if body.role else None,
        reset_password=body.reset_password,
    )
    return UserUpdated(user=user_out(updated.user, updated.role), temporary_password=temp)


# ----------------------------------------------------------------------------- knowledge bases


@router.get("/knowledge-bases", response_model=list[KnowledgeBaseOut])
def list_kbs(principal: PrincipalDep, c: ContainerDep) -> list[KnowledgeBaseOut]:
    return [kb_out(k) for k in c.admin.list_readable_kbs(principal)]


@router.post("/knowledge-bases", response_model=KnowledgeBaseOut, status_code=201)
def create_kb(body: KnowledgeBaseCreate, principal: PrincipalDep, c: ContainerDep) -> KnowledgeBaseOut:
    return kb_out(c.admin.create_kb(principal, body.title, body.description))


@router.patch("/knowledge-bases/{kb_id}", response_model=KnowledgeBaseOut)
def update_kb(kb_id: UUID, body: KnowledgeBaseUpdate, principal: PrincipalDep, c: ContainerDep) -> KnowledgeBaseOut:
    return kb_out(
        c.admin.update_kb(principal, kb_id, title=body.title, description=body.description, status=body.status)
    )


@router.get("/knowledge-bases/{kb_id}/grants", response_model=list[GrantOut])
def list_grants(kb_id: UUID, principal: PrincipalDep, c: ContainerDep) -> list[GrantOut]:
    return [
        GrantOut(
            knowledge_base_id=g.knowledge_base_id, user_id=g.user_id, permission=g.permission, created_at=g.created_at
        )
        for g in c.admin.list_grants(principal, kb_id)
    ]


@router.put("/knowledge-bases/{kb_id}/grants/{user_id}", response_model=GrantOut)
def put_grant(
    kb_id: UUID, user_id: UUID, principal: PrincipalDep, c: ContainerDep, body: GrantRequest | None = None
) -> GrantOut:
    g = c.admin.grant(principal, kb_id, user_id, (body or GrantRequest()).permission)
    return GrantOut(
        knowledge_base_id=g.knowledge_base_id, user_id=g.user_id, permission=g.permission, created_at=g.created_at
    )


@router.delete("/knowledge-bases/{kb_id}/grants/{user_id}", status_code=204)
def delete_grant(kb_id: UUID, user_id: UUID, principal: PrincipalDep, c: ContainerDep) -> Response:
    c.admin.revoke(principal, kb_id, user_id)
    return Response(status_code=204)


@router.get("/feedback")
def my_feedback(
    principal: PrincipalDep, c: ContainerDep, offset: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=200)
) -> list[dict[str, object]]:
    """Personal feedback review: only the caller's own feedback, never other users' conversations."""
    with c.uow() as uow:
        rows = uow.feedback.list_own(principal.user_id, offset, limit)
    return [{k: (str(v) if k == "message_id" else v) for k, v in r.items()} for r in rows]
