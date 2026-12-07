"""Documents, versions, previews, source downloads and jobs."""

from __future__ import annotations

from collections.abc import Iterator
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, Query, Request, Response, UploadFile
from fastapi.responses import StreamingResponse
from starlette.concurrency import run_in_threadpool

from api.deps import ContainerDep, PrincipalDep
from api.mappers import document_out, job_out, version_out
from contracts.v1 import DocumentList, DocumentOut, DocumentVersionOut, JobOut, OcrRetryRequest, PageOut, UploadAccepted
from domain.errors import PayloadTooLarge, ValidationFailed

router = APIRouter(prefix="/api/v1")

_MULTIPART_OVERHEAD = 1024 * 1024


def _check_content_length(request: Request, max_bytes: int) -> None:
    raw = request.headers.get("content-length")
    if raw is None:
        raise ValidationFailed("Content-Length header is required for uploads.", code="length_required")
    try:
        length = int(raw)
    except ValueError as exc:
        raise ValidationFailed("invalid Content-Length", code="length_required") from exc
    if length > max_bytes + _MULTIPART_OVERHEAD:
        raise PayloadTooLarge(
            f"Ֆայլը գերազանցում է {max_bytes // (1024 * 1024)} ՄԲ սահմանաչափը։", code="file_too_large"
        )


async def _single_file(request: Request, c: ContainerDep) -> tuple[UploadFile, dict[str, str]]:
    _check_content_length(request, c.settings.max_upload_bytes)
    form = await request.form(max_files=1, max_fields=5)
    files = [v for v in form.values() if isinstance(v, UploadFile) or hasattr(v, "filename")]
    if len(files) != 1:
        raise ValidationFailed("Ուղարկեք ճիշտ մեկ ֆայլ։", code="one_file_required")
    fields = {k: v for k, v in form.items() if isinstance(v, str)}
    return files[0], fields  # type: ignore[return-value]


@router.post("/documents", response_model=UploadAccepted, status_code=202)
async def upload(request: Request, principal: PrincipalDep, c: ContainerDep, response: Response) -> UploadAccepted:
    upload_file, fields = await _single_file(request, c)
    try:
        kb_id = UUID(fields.get("knowledge_base_id", ""))
    except ValueError as exc:
        raise ValidationFailed("knowledge_base_id is required", code="validation_failed") from exc
    try:
        result = await run_in_threadpool(
            c.documents.upload, principal, kb_id, upload_file.filename or "", upload_file.file
        )
    finally:
        await upload_file.close()
    if result.duplicate:
        response.status_code = 200
    return UploadAccepted(
        document_id=result.document_id, version_id=result.version_id, job_id=result.job_id, duplicate=result.duplicate
    )


@router.get("/documents", response_model=DocumentList)
def list_documents(
    principal: PrincipalDep,
    c: ContainerDep,
    knowledge_base_id: UUID | None = None,
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
) -> DocumentList:
    views, total = c.documents.list_documents(
        principal, [knowledge_base_id] if knowledge_base_id else None, offset, limit
    )
    return DocumentList(items=[document_out(v) for v in views], total=total, offset=offset, limit=limit)


@router.get("/documents/{document_id}", response_model=DocumentOut)
def get_document(document_id: UUID, principal: PrincipalDep, c: ContainerDep) -> DocumentOut:
    return document_out(c.documents.get(principal, document_id))


@router.get("/documents/{document_id}/versions", response_model=list[DocumentVersionOut])
def list_versions(document_id: UUID, principal: PrincipalDep, c: ContainerDep) -> list[DocumentVersionOut]:
    return [v for v in (version_out(x) for x in c.documents.versions(principal, document_id)) if v is not None]


@router.post("/documents/{document_id}/versions", response_model=UploadAccepted, status_code=202)
async def upload_version(
    document_id: UUID, request: Request, principal: PrincipalDep, c: ContainerDep, response: Response
) -> UploadAccepted:
    upload_file, _fields = await _single_file(request, c)
    try:
        result = await run_in_threadpool(
            c.documents.upload_new_version, principal, document_id, upload_file.filename or "", upload_file.file
        )
    finally:
        await upload_file.close()
    if result.duplicate:
        response.status_code = 200
    return UploadAccepted(
        document_id=result.document_id, version_id=result.version_id, job_id=result.job_id, duplicate=result.duplicate
    )


@router.post("/documents/{document_id}/reindex", response_model=UploadAccepted, status_code=202)
def reindex(document_id: UUID, principal: PrincipalDep, c: ContainerDep) -> UploadAccepted:
    r = c.documents.reindex(principal, document_id)
    return UploadAccepted(document_id=r.document_id, version_id=r.version_id, job_id=r.job_id)


@router.delete("/documents/{document_id}", status_code=202)
def delete_document(document_id: UUID, principal: PrincipalDep, c: ContainerDep) -> dict[str, str]:
    job_id = c.documents.delete(principal, document_id)
    return {"job_id": str(job_id)}


@router.post("/documents/{document_id}/versions/{version_id}/acknowledge-review", status_code=202)
def acknowledge_review(document_id: UUID, version_id: UUID, principal: PrincipalDep, c: ContainerDep) -> dict[str, str]:
    return {"job_id": str(c.documents.acknowledge_review(principal, document_id, version_id))}


@router.post("/documents/{document_id}/versions/{version_id}/pages/{page}/ocr", status_code=202)
def retry_ocr(
    document_id: UUID, version_id: UUID, page: int, body: OcrRetryRequest, principal: PrincipalDep, c: ContainerDep
) -> dict[str, str]:
    job_id = c.documents.retry_ocr(principal, document_id, version_id, page, dpi=body.dpi, languages=body.languages)
    return {"job_id": str(job_id)}


@router.get("/documents/{document_id}/versions/{version_id}/pages-text", response_model=list[PageOut])
def pages_text(document_id: UUID, version_id: UUID, principal: PrincipalDep, c: ContainerDep) -> list[PageOut]:
    return [
        PageOut(
            page_number=p.page_number,
            printed_label=p.printed_label,
            method=p.method.value,
            quality=dict(p.quality),
            warnings=list(p.warnings),
            needs_review=p.needs_review,
            text=p.text,
        )
        for p in c.documents.list_pages(principal, document_id, version_id)
    ]


def _stream(fh) -> Iterator[bytes]:  # type: ignore[no-untyped-def]
    try:
        while chunk := fh.read(256 * 1024):
            yield chunk
    finally:
        fh.close()


@router.get("/documents/{document_id}/versions/{version_id}/source")
def download_source(document_id: UUID, version_id: UUID, principal: PrincipalDep, c: ContainerDep) -> StreamingResponse:
    fh, name, mime, size = c.documents.open_source(principal, document_id, version_id)
    headers = {
        "Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}",
        "Content-Length": str(size),
        "Cache-Control": "no-store, private",
    }
    return StreamingResponse(_stream(fh), media_type=mime, headers=headers)


@router.get("/documents/{document_id}/versions/{version_id}/pages/{page}")
async def page_preview(
    document_id: UUID, version_id: UUID, page: int, principal: PrincipalDep, c: ContainerDep
) -> Response:
    png = await run_in_threadpool(c.documents.render_page, principal, document_id, version_id, page)
    return Response(content=png, media_type="image/png", headers={"Cache-Control": "no-store, private"})


@router.get("/jobs/{job_id}", response_model=JobOut)
def get_job(job_id: UUID, principal: PrincipalDep, c: ContainerDep) -> JobOut:
    return job_out(c.documents.get_job(principal, job_id))


@router.post("/jobs/{job_id}/cancel", response_model=JobOut)
def cancel_job(job_id: UUID, principal: PrincipalDep, c: ContainerDep) -> JobOut:
    return job_out(c.documents.cancel_job(principal, job_id))
