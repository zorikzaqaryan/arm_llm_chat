"""Upload type verification (PDF via pdfium, DOCX via zip structure) and bounded page rendering."""

from __future__ import annotations

import io
import threading
import zipfile

import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_c

from application.documents import DOCX_MIME, PDF_MIME, FileInfo
from domain.errors import PayloadTooLarge, ValidationFailed

# pdfium is not thread-safe; FastAPI runs sync endpoints in a thread pool.
PDFIUM_LOCK = threading.Lock()

_DOCX_MAIN = "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"
_MACRO_MARKERS = ("macroenabled", "vbaproject", "vbadata")
_MAX_ZIP_ENTRIES = 5000
_MAX_UNCOMPRESSED = 300 * 1024 * 1024
_MAX_RATIO = 120
_EXECUTABLE_MAGIC = (b"MZ", b"\x7fELF", b"\xcf\xfa\xed\xfe", b"\xca\xfe\xba\xbe", b"#!")


class UploadInspector:
    def inspect(self, path: str, head: bytes, declared_extension: str, *, max_pages: int) -> FileInfo:
        if head.startswith(_EXECUTABLE_MAGIC):
            raise ValidationFailed("Գործարկվող ֆայլերը չեն ընդունվում։", code="unsupported_file_type")
        if declared_extension == ".pdf":
            return self._pdf(path, head, max_pages)
        if declared_extension == ".docx":
            return self._docx(path, head)
        raise ValidationFailed("Աջակցվում են միայն PDF և DOCX ֆայլեր։", code="unsupported_file_type")

    @staticmethod
    def _pdf(path: str, head: bytes, max_pages: int) -> FileInfo:
        if b"%PDF-" not in head[:1024]:
            raise ValidationFailed("Ֆայլը վավեր PDF չէ։", code="invalid_pdf")
        with PDFIUM_LOCK:
            try:
                pdf = pdfium.PdfDocument(path)
            except pdfium.PdfiumError as exc:
                if getattr(exc, "err_code", None) == pdfium_c.FPDF_ERR_PASSWORD or "password" in str(exc).lower():
                    raise ValidationFailed(
                        "Գաղտնաբառով պաշտպանված PDF-ները չեն աջակցվում։ Վերբեռնեք առանց գաղտնաբառի տարբերակը։",
                        code="encrypted_pdf",
                    ) from exc
                raise ValidationFailed("PDF ֆայլը վնասված է կամ չի կարող բացվել։", code="invalid_pdf") from exc
            # PDFs that open without a user password but carry owner restrictions are accepted
            # (text remains extractable); anything requiring a password is rejected above.
            try:
                pages = len(pdf)
            finally:
                pdf.close()
        if pages == 0:
            raise ValidationFailed("PDF ֆայլում էջեր չկան։", code="invalid_pdf")
        if pages > max_pages:
            raise PayloadTooLarge(f"PDF-ը գերազանցում է {max_pages} էջի սահմանաչափը։", code="too_many_pages")
        return FileInfo(mime_type=PDF_MIME, page_count=pages)

    @staticmethod
    def _docx(path: str, head: bytes) -> FileInfo:
        if not head.startswith(b"PK\x03\x04"):
            raise ValidationFailed("Ֆայլը վավեր DOCX չէ։", code="invalid_docx")
        try:
            with zipfile.ZipFile(path) as zf:
                infos = zf.infolist()
                if len(infos) > _MAX_ZIP_ENTRIES:
                    raise ValidationFailed("DOCX ֆայլի կառուցվածքը անթույլատրելի է։", code="invalid_docx")
                total = 0
                for info in infos:
                    name = info.filename.lower()
                    if any(m in name for m in _MACRO_MARKERS):
                        raise ValidationFailed("Մակրոներով Office փաստաթղթերը չեն ընդունվում։", code="macro_document")
                    if info.flag_bits & 0x1:
                        raise ValidationFailed("Գաղտնագրված DOCX-երը չեն աջակցվում։", code="encrypted_docx")
                    total += info.file_size
                    if info.compress_size and info.file_size / max(info.compress_size, 1) > _MAX_RATIO:
                        raise ValidationFailed("DOCX ֆայլի սեղմման հարաբերակցությունը կասկածելի է։", code="zip_bomb")
                if total > _MAX_UNCOMPRESSED:
                    raise ValidationFailed("DOCX ֆայլի բովանդակությունը չափազանց մեծ է։", code="zip_bomb")
                content_types = zf.read("[Content_Types].xml").decode("utf-8", "replace").lower()
        except (zipfile.BadZipFile, KeyError) as exc:
            raise ValidationFailed("Ֆայլը վավեր DOCX չէ։", code="invalid_docx") from exc
        if "macroenabled" in content_types:
            raise ValidationFailed("Մակրոներով Office փաստաթղթերը չեն ընդունվում։", code="macro_document")
        if _DOCX_MAIN not in content_types:
            raise ValidationFailed("Ֆայլը վավեր DOCX չէ։", code="invalid_docx")
        return FileInfo(mime_type=DOCX_MIME, page_count=None)


class PdfiumPageRenderer:
    def render_png(self, path: str, page_number: int, *, max_pixels: int) -> bytes:
        with PDFIUM_LOCK:
            pdf = pdfium.PdfDocument(path)
            try:
                page = pdf[page_number - 1]
                width, height = page.get_size()  # PDF points (1/72 inch)
                scale = min(2.0, (max_pixels / max(width * height, 1.0)) ** 0.5)
                bitmap = page.render(scale=scale)
                image = bitmap.to_pil()
                page.close()
            finally:
                pdf.close()
        buf = io.BytesIO()
        image.save(buf, format="PNG", optimize=True)
        return buf.getvalue()
