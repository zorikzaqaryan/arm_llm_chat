"""Domain errors with stable machine codes. Messages must be safe to show to end users."""

from __future__ import annotations

from typing import Any


class DomainError(Exception):
    code = "internal_error"
    http_status = 500
    default_message = "Ներքին սխալ։"

    def __init__(self, message: str | None = None, *, code: str | None = None, **details: Any) -> None:
        super().__init__(message or self.default_message)
        self.message = message or self.default_message
        if code:
            self.code = code
        self.details = details


class Unauthenticated(DomainError):
    code = "unauthenticated"
    http_status = 401
    default_message = "Անհրաժեշտ է մուտք գործել։"


class Forbidden(DomainError):
    code = "forbidden"
    http_status = 403
    default_message = "Այս գործողությունը թույլատրված չէ։"


class NotFound(DomainError):
    """Also used for objects outside the caller's scope, to avoid revealing existence."""

    code = "not_found"
    http_status = 404
    default_message = "Չի գտնվել։"


class Conflict(DomainError):
    code = "conflict"
    http_status = 409
    default_message = "Հակասություն ընթացիկ վիճակի հետ։"


class ValidationFailed(DomainError):
    code = "validation_failed"
    http_status = 422
    default_message = "Մուտքային տվյալները անվավեր են։"


class PayloadTooLarge(DomainError):
    code = "payload_too_large"
    http_status = 413
    default_message = "Ֆայլը չափազանց մեծ է։"


class RateLimited(DomainError):
    code = "rate_limited"
    http_status = 429
    default_message = "Չափազանց շատ հարցումներ։ Փորձեք մի փոքր ուշ։"


class Busy(DomainError):
    code = "busy"
    http_status = 429
    default_message = "Համակարգը զբաղված է։ Փորձեք մի փոքր ուշ։"


class ServiceUnavailable(DomainError):
    code = "service_unavailable"
    http_status = 503
    default_message = "Ծառայությունը ժամանակավորապես անհասանելի է։"


class ScopeMissing(DomainError):
    """Raised when a search is attempted without a server-computed AuthorizedScope."""

    code = "scope_missing"
    http_status = 500
    default_message = "Որոնման թույլտվությունների շրջանակը բացակայում է։"


class ScopeChanged(DomainError):
    code = "scope_changed"
    http_status = 409
    default_message = "Մուտքի իրավունքները կամ աղբյուրները փոխվել են պատասխանի ընթացքում։ Կրկնեք հարցումը։"


class GenerationFailed(DomainError):
    code = "generation_failed"
    http_status = 502
    default_message = "Մոդելը չկարողացավ վավեր պատասխան ձևավորել։"


class PermanentJobError(DomainError):
    """Non-transient ingestion failure: do not retry."""

    code = "permanent_job_error"


class TransientJobError(DomainError):
    """Retryable ingestion failure (network, temporarily unavailable service)."""

    code = "transient_job_error"


class LeaseLost(DomainError):
    code = "lease_lost"


class JobCancelled(DomainError):
    code = "cancelled"
