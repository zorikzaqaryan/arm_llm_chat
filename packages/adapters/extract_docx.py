"""DOCX extraction (python-docx): paragraphs, headings, tables with stable anchors.

Word documents have no fixed pages; citations use section/paragraph anchors (docx.p<N>, docx.t<N>).
No page numbers are invented.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

from domain.errors import JobCancelled, PermanentJobError
from domain.models import BlockKind, ExtractedBlock, ExtractedDocument, ExtractedPage, PageMethod
from domain.text import clean_source_text

_HEADING_STYLE = re.compile(r"^(heading|title|վերնագիր|заголовок)\s*(\d*)", re.IGNORECASE)


def _heading_level(paragraph: Any) -> int | None:
    style = getattr(paragraph.style, "name", "") or ""
    m = _HEADING_STYLE.match(style.strip())
    if m:
        return int(m.group(2)) if m.group(2) else 1
    ppr = paragraph._p.pPr  # outline level set directly on the paragraph
    if (
        ppr is not None
        and ppr.find("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}outlineLvl") is not None
    ):
        el = ppr.find("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}outlineLvl")
        val = el.get("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}val")
        if val is not None and val.isdigit() and int(val) < 9:
            return int(val) + 1
    return None


class DocxExtractor:
    @property
    def fingerprint(self) -> str:
        return "docx:python-docx-1"

    def extract(self, blob_path: str, mime_type: str, *, should_cancel: Callable[[], bool]) -> ExtractedDocument:
        try:
            import docx
            from docx.table import Table
            from docx.text.paragraph import Paragraph
        except ImportError as exc:  # pragma: no cover - dependency is part of the worker image
            raise PermanentJobError("python-docx is not installed", code="extractor_unavailable") from exc
        try:
            document = docx.Document(blob_path)
        except Exception as exc:
            raise PermanentJobError("DOCX ֆայլը չի կարող բացվել։", code="invalid_docx") from exc

        blocks: list[ExtractedBlock] = []
        path: list[str] = []
        p_index = 0
        t_index = 0
        body = document.element.body
        for child in body.iterchildren():
            if should_cancel():
                raise JobCancelled()
            tag = child.tag.rsplit("}", 1)[-1]
            if tag == "p":
                p_index += 1
                para = Paragraph(child, document)
                text = clean_source_text(para.text)
                if not text:
                    continue
                anchor = f"docx.p{p_index}"
                level = _heading_level(para)
                if level is not None:
                    path = [*path[: level - 1], text]
                    blocks.append(ExtractedBlock(BlockKind.HEADING, text, None, anchor, tuple(path), level))
                    continue
                style = (getattr(para.style, "name", "") or "").lower()
                kind = BlockKind.LIST_ITEM if "list" in style else BlockKind.PARAGRAPH
                blocks.append(ExtractedBlock(kind, text, None, anchor, tuple(path)))
            elif tag == "tbl":
                t_index += 1
                table = Table(child, document)
                rows = []
                for row in table.rows:
                    cells: list[str] = []
                    for cell in row.cells:
                        value = clean_source_text(cell.text)
                        if cells and value == cells[-1] and value:
                            continue  # merged cells repeat their text
                        cells.append(value)
                    if any(cells):
                        rows.append(cells)
                if not rows:
                    continue
                header, data = rows[0], rows[1:]
                if not data:
                    header, data = [], rows
                text = "\n".join(" | ".join(r) for r in rows)
                blocks.append(
                    ExtractedBlock(
                        BlockKind.TABLE,
                        text,
                        None,
                        f"docx.t{t_index}",
                        tuple(path),
                        None,
                        None,
                        {"header": header, "rows": data, "caption": ""},
                    )
                )
        if not any(b.text.strip() for b in blocks):
            raise PermanentJobError("Փաստաթղթից տեքստ չհաջողվեց դուրս բերել։", code="no_text")
        full = "\n\n".join(b.text for b in blocks)
        page = ExtractedPage(page_number=1, method=PageMethod.DOCX, text=full, quality={"chars": float(len(full))})
        return ExtractedDocument(
            mime_type=mime_type, pages=(page,), blocks=tuple(blocks), engine={"docx": "python-docx"}, warnings=()
        )

    def rerun_ocr(self, blob_path: str, page_number: int, *, dpi: int, languages: str) -> ExtractedPage:
        raise PermanentJobError("OCR does not apply to DOCX", code="not_applicable")


class RoutingExtractor:
    """Dispatch by MIME type to the PDF or DOCX extractor."""

    def __init__(self, pdf: Any, docx_extractor: DocxExtractor) -> None:
        self.pdf = pdf
        self.docx = docx_extractor

    @property
    def fingerprint(self) -> str:
        return f"{self.pdf.fingerprint}|{self.docx.fingerprint}"

    def extract(self, blob_path: str, mime_type: str, *, should_cancel: Callable[[], bool]) -> ExtractedDocument:
        if mime_type == "application/pdf":
            return self.pdf.extract(blob_path, mime_type, should_cancel=should_cancel)  # type: ignore[no-any-return]
        return self.docx.extract(blob_path, mime_type, should_cancel=should_cancel)

    def rerun_ocr(self, blob_path: str, page_number: int, *, dpi: int, languages: str) -> ExtractedPage:
        return self.pdf.rerun_ocr(blob_path, page_number, dpi=dpi, languages=languages)  # type: ignore[no-any-return]

    def ocr_page_with_blocks(self, blob_path: str, page_number: int, *, dpi: int, languages: str) -> Any:
        return self.pdf.ocr_page_with_blocks(blob_path, page_number, dpi=dpi, languages=languages)
