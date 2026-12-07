"""Role to permission mapping. Roles are only meaningful within a workspace membership."""

from __future__ import annotations

from enum import StrEnum


class Role(StrEnum):
    MANAGER = "manager"
    CLIENT = "client"


class Permission(StrEnum):
    KB_MANAGE = "kb:manage"
    KB_READ_ALL = "kb:read_all"  # explicit manager policy: read every normal KB in own workspace
    KB_READ_GRANTED = "kb:read_granted"
    DOCUMENT_WRITE = "document:write"
    DOCUMENT_REVIEW = "document:review"
    GRANT_MANAGE = "grant:manage"
    USER_MANAGE = "user:manage"
    JOB_READ = "job:read"
    CHAT_USE = "chat:use"
    FEEDBACK_REVIEW_OWN = "feedback:review_own"
    SOURCE_READ_HISTORIC = "source:read_historic"
    METRICS_READ = "metrics:read"  # workspace latency summaries; durations only, never content


ROLE_PERMISSIONS: dict[Role, frozenset[Permission]] = {
    Role.MANAGER: frozenset(
        {
            Permission.KB_MANAGE,
            Permission.KB_READ_ALL,
            Permission.KB_READ_GRANTED,
            Permission.DOCUMENT_WRITE,
            Permission.DOCUMENT_REVIEW,
            Permission.GRANT_MANAGE,
            Permission.USER_MANAGE,
            Permission.JOB_READ,
            Permission.CHAT_USE,
            Permission.FEEDBACK_REVIEW_OWN,
            Permission.SOURCE_READ_HISTORIC,
            Permission.METRICS_READ,
        }
    ),
    Role.CLIENT: frozenset(
        {
            Permission.KB_READ_GRANTED,
            Permission.CHAT_USE,
            Permission.FEEDBACK_REVIEW_OWN,
        }
    ),
}


def permissions_for(role: Role, *, client_uploads_enabled: bool = False) -> frozenset[Permission]:
    perms = ROLE_PERMISSIONS[role]
    if role is Role.CLIENT and client_uploads_enabled:
        # Client uploads are disabled in version 1; enabling requires an ownership/grant policy review.
        raise NotImplementedError("Client uploads require a reviewed ownership policy (spec section 5.1).")
    return perms
