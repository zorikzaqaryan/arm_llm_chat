"""PDF extraction with page-level native/OCR routing.

1. pdfium inspects every page's native text layer and a low-resolution render (ink coverage).
2. Usable native pages are parsed by Docling (layout, headings, tables, provenance) with OCR off;
   if Docling is not installed or fails, a pdfium line-based parser is used and a warning recorded.
3. Unusable/scanned pages are rendered (~300 DPI, pixel-capped) and OCR'd with Tesseract `hye`.
   Docling table structure is then run on those pages so scanned tables keep their cells.
4. Blocks are merged in original page order: one route per page, so no duplicate native+OCR text.
   A first-page running header is kept when it carries a document title.
"""

from __future__ import annotations

import csv
import io
import logging
import os
import re
import shutil
import subprocess
import tempfile
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import pypdfium2 as pdfium
from PIL import Image, ImageStat

from adapters.file_inspect import PDFIUM_LOCK
from domain.errors import JobCancelled, PermanentJobError
from domain.models import BlockKind, ExtractedBlock, ExtractedDocument, ExtractedPage, PageMethod
from domain.text import armenian_ratio, clean_source_text

log = logging.getLogger(__name__)

_HEADING_ARTICLE = re.compile(r"^(Հոդված|ՀՈԴՎԱԾ)\s+\d+[\.\d]*")
_HEADING_CHAPTER = re.compile(r"^(Գ\s*Լ\s*ՈՒ\s*Խ|ԳԼՈՒԽ|ԲԱԺԻՆ|Բ\s*Ա\s*Ժ\s*Ի\s*Ն|ՄԱՍ)\s*\d*")
_NUMBERED = re.compile(r"^(\d+[\.\)]|\d+\.\d+[\.\)]?|[ա-ֆ]\)|\(\d+\))\s")
_PAGE_NUMBER = re.compile(r"^\s*(?:էջ\s*)?(\d{1,4})\s*$", re.IGNORECASE)
_TERMINAL = ("։", ":", ".", ";", "?", "!", "…")


@dataclass
class _RawBlock:
    kind: BlockKind
    text: str
    page: int
    heading_level: int | None = None
    bbox: tuple[float, float, float, float] | None = None
    table: dict[str, Any] | None = None


@dataclass
class _PageProbe:
    number: int
    native_text: str
    label: str | None
    ink_ratio: float
    quality: dict[str, float] = field(default_factory=dict)
    route: PageMethod = PageMethod.NATIVE
    reason: str = ""


def _is_upper_armenian(line: str) -> bool:
    letters = [c for c in line if c.isalpha()]
    return len(letters) >= 4 and armenian_ratio(line) > 0.8 and all(not c.islower() for c in letters)


def assess_native_text(text: str, ink_ratio: float, *, min_chars: int) -> tuple[PageMethod, dict[str, float], str]:
    """Decide whether a page's native text layer is usable. Armenian share is one signal only."""
    stripped = "".join(text.split())
    n = len(stripped)
    replacement = sum(1 for c in stripped if c == "\ufffd" or "\ue000" <= c <= "\uf8ff" or (ord(c) < 32))
    latin1_sup = sum(1 for c in stripped if "\u00c0" <= c <= "\u00ff")
    letters = sum(1 for c in stripped if c.isalpha())
    digits = sum(1 for c in stripped if c.isdigit())
    quality = {
        "chars": float(n),
        "armenian_ratio": round(armenian_ratio(text), 3),
        "replacement_ratio": round(replacement / n, 3) if n else 0.0,
        "latin1_supplement_ratio": round(latin1_sup / n, 3) if n else 0.0,
        "letter_ratio": round(letters / n, 3) if n else 0.0,
        "digit_ratio": round(digits / n, 3) if n else 0.0,
        "ink_ratio": round(ink_ratio, 4),
    }
    if n == 0 and ink_ratio < 0.0005:
        return PageMethod.EMPTY, quality, "blank"
    if n < min_chars and ink_ratio >= 0.0005:
        return PageMethod.OCR, quality, "little_text_with_ink"
    if n and quality["replacement_ratio"] > 0.05:
        return PageMethod.OCR, quality, "replacement_characters"
    if n and quality["latin1_supplement_ratio"] > 0.2:
        return PageMethod.OCR, quality, "legacy_font_encoding"  # e.g. ArmSCII glyphs mapped to Latin-1
    if n and quality["letter_ratio"] + quality["digit_ratio"] < 0.4:
        return PageMethod.OCR, quality, "implausible_characters"
    if n == 0:
        return PageMethod.EMPTY, quality, "no_text_low_ink"
    return PageMethod.NATIVE, quality, "native_ok"


class PdfExtractor:
    def __init__(
        self,
        *,
        engine: str = "docling",
        ocr_languages: str = "hye",
        ocr_dpi: int = 300,
        ocr_max_pixels: int = 40_000_000,
        ocr_timeout_seconds: int = 300,
        min_chars_per_page: int = 40,
        ocr_min_mean_confidence: float = 60.0,
        docling_artifacts_path: str | None = None,
        docling_batch_pages: int = 4,  # the job lease (600 s) is renewed per batch; dense tables take ~50 s/page
    ) -> None:
        self.engine = engine
        self.ocr_languages = ocr_languages
        self.ocr_dpi = ocr_dpi
        self.ocr_max_pixels = ocr_max_pixels
        self.ocr_timeout = ocr_timeout_seconds
        self.min_chars = min_chars_per_page
        self.ocr_min_conf = ocr_min_mean_confidence
        self.docling_artifacts_path = docling_artifacts_path
        self.docling_batch_pages = max(1, docling_batch_pages)
        self._docling_converter: Any = None
        self._docling_ocr_converter: Any = None

    @property
    def fingerprint(self) -> str:
        return f"pdf:{self.engine}:{self.ocr_languages}:{self.ocr_dpi}:{tesseract_version()}"

    # ------------------------------------------------------------------ entry
    def extract(self, blob_path: str, mime_type: str, *, should_cancel: Callable[[], bool]) -> ExtractedDocument:
        probes = self._probe(blob_path)
        warnings: list[str] = []
        native_pages = [p.number for p in probes if p.route is PageMethod.NATIVE]
        native_blocks: dict[int, list[_RawBlock]] = {}
        engine_used = "none"
        if native_pages:
            if self.engine == "docling":
                try:
                    native_blocks = self._docling_blocks(blob_path, set(native_pages), should_cancel)
                    engine_used = "docling"
                except ImportError:
                    warnings.append("docling_unavailable_used_pdfium")
                except Exception as exc:  # noqa: BLE001 - parser failures on untrusted input
                    log.warning("docling failed, falling back to pdfium: %s", type(exc).__name__)
                    warnings.append(f"docling_failed_used_pdfium:{type(exc).__name__}")
            if engine_used != "docling":
                native_blocks = self._pdfium_blocks(probes)
                engine_used = "pdfium"
        if should_cancel():
            raise JobCancelled()

        pages: list[ExtractedPage] = []
        raw_blocks: list[_RawBlock] = []
        ocr_pages: list[int] = []
        for probe in probes:
            if should_cancel():
                raise JobCancelled()
            if probe.route is PageMethod.NATIVE:
                blocks = native_blocks.get(probe.number, [])
                if not blocks and probe.native_text.strip():
                    blocks = [_RawBlock(BlockKind.PARAGRAPH, clean_source_text(probe.native_text), probe.number)]
                text = "\n\n".join(b.text for b in blocks)
                page = ExtractedPage(
                    page_number=probe.number,
                    method=PageMethod.NATIVE,
                    text=text,
                    printed_label=probe.label,
                    quality=probe.quality,
                    warnings=(),
                    needs_review=False,
                )
            elif probe.route is PageMethod.OCR:
                page, blocks = self._ocr_page(blob_path, probe, dpi=self.ocr_dpi, languages=self.ocr_languages)
                ocr_pages.append(probe.number)
            else:
                page = ExtractedPage(
                    page_number=probe.number,
                    method=PageMethod.EMPTY,
                    text="",
                    printed_label=probe.label,
                    quality=probe.quality,
                    warnings=("blank_page",),
                    needs_review=False,
                )
                blocks = []
            pages.append(page)
            raw_blocks.extend(blocks)

        if ocr_pages and self.engine == "docling":
            try:
                table_blocks = self._docling_ocr_tables(blob_path, set(ocr_pages), should_cancel)
            except ImportError:
                warnings.append("docling_unavailable_skipped_ocr_tables")
                table_blocks = {}
            except Exception as exc:  # noqa: BLE001 - parser failures on untrusted input
                log.warning("docling OCR tables failed: %s", type(exc).__name__)
                warnings.append(f"docling_ocr_tables_failed:{type(exc).__name__}")
                table_blocks = {}
            if table_blocks:
                raw_blocks.extend(block for page_no in sorted(table_blocks) for block in table_blocks[page_no])
                raw_blocks.sort(key=lambda b: b.page)
                pages = [
                    ExtractedPage(
                        page_number=page.page_number,
                        method=page.method,
                        text="\n\n".join(b.text for b in raw_blocks if b.page == page.page_number),
                        printed_label=page.printed_label,
                        quality=page.quality,
                        warnings=page.warnings,
                        needs_review=page.needs_review,
                    )
                    if page.page_number in table_blocks
                    else page
                    for page in pages
                ]

        if not any(b.text.strip() for b in raw_blocks):
            if any(p.needs_review for p in pages):
                warnings.append("no_text_extracted")
            else:
                raise PermanentJobError("Փաստաթղթից տեքստ չհաջողվեց դուրս բերել։", code="no_text")
        engine = {
            "native": engine_used,
            "ocr": f"tesseract {tesseract_version()} ({self.ocr_languages}, {self.ocr_dpi}dpi)",
            "router": "armchat-page-router-1",
        }
        return ExtractedDocument(
            mime_type=mime_type,
            pages=tuple(pages),
            blocks=tuple(assign_sections(raw_blocks)),
            engine=engine,
            warnings=tuple(warnings),
        )

    def rerun_ocr(self, blob_path: str, page_number: int, *, dpi: int, languages: str) -> ExtractedPage:
        page, _ = self.ocr_page_with_blocks(blob_path, page_number, dpi=dpi, languages=languages)
        return page

    def ocr_page_with_blocks(
        self, blob_path: str, page_number: int, *, dpi: int, languages: str
    ) -> tuple[ExtractedPage, list[ExtractedBlock]]:
        probes = self._probe(blob_path, only=page_number)
        page, raw = self._ocr_page(blob_path, probes[0], dpi=dpi, languages=languages)
        if self.engine == "docling":
            try:
                tables = self._docling_ocr_tables(blob_path, {page_number}).get(page_number, [])
            except Exception:  # noqa: BLE001 - keep the Tesseract page if table parsing fails
                tables = []
            if tables:
                raw = [*raw, *tables]
                page = ExtractedPage(
                    page_number=page.page_number,
                    method=page.method,
                    text="\n\n".join(b.text for b in raw),
                    printed_label=page.printed_label,
                    quality=page.quality,
                    warnings=page.warnings,
                    needs_review=page.needs_review,
                )
        return page, assign_sections(raw)

    # ------------------------------------------------------------------ probing
    def _probe(self, path: str, only: int | None = None) -> list[_PageProbe]:
        probes: list[_PageProbe] = []
        with PDFIUM_LOCK:
            try:
                pdf = pdfium.PdfDocument(path)
            except pdfium.PdfiumError as exc:
                raise PermanentJobError("PDF ֆայլը չի կարող բացվել։", code="invalid_pdf") from exc
            try:
                numbers = [only] if only else list(range(1, len(pdf) + 1))
                for number in numbers:
                    page = pdf[number - 1]
                    textpage = page.get_textpage()
                    text = textpage.get_text_range() or ""
                    textpage.close()
                    image = page.render(scale=1.0).to_pil().convert("L")  # 72 DPI ink probe
                    ink = _ink_ratio(image)
                    page.close()
                    label = None
                    try:
                        label = pdf.get_page_label(number - 1) or None
                    except Exception:  # noqa: BLE001
                        label = None
                    probes.append(_PageProbe(number=number, native_text=text, label=label, ink_ratio=ink))
            finally:
                pdf.close()
        for probe in probes:
            route, quality, reason = assess_native_text(probe.native_text, probe.ink_ratio, min_chars=self.min_chars)
            probe.route, probe.quality, probe.reason = route, quality, reason
            if probe.label is None:
                probe.label = _printed_label(probe.native_text)
        return probes

    # ------------------------------------------------------------------ native: Docling
    def _converter(self) -> Any:
        if self._docling_converter is None:
            from docling.datamodel.base_models import InputFormat
            from docling.datamodel.pipeline_options import PdfPipelineOptions
            from docling.document_converter import DocumentConverter, PdfFormatOption

            options = PdfPipelineOptions()
            options.do_ocr = False  # OCR is routed per page to Tesseract hye below
            options.do_table_structure = True
            options.enable_remote_services = False
            if self.docling_artifacts_path:
                options.artifacts_path = self.docling_artifacts_path
            self._docling_converter = DocumentConverter(
                format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=options)}
            )
        return self._docling_converter

    def _ocr_table_converter(self) -> Any:
        if self._docling_ocr_converter is None:
            from docling.datamodel.base_models import InputFormat
            from docling.datamodel.pipeline_options import PdfPipelineOptions
            from docling.document_converter import DocumentConverter, PdfFormatOption

            options = PdfPipelineOptions()
            options.do_ocr = True
            options.do_table_structure = True
            options.enable_remote_services = False
            if self.docling_artifacts_path:
                options.artifacts_path = self.docling_artifacts_path
            self._docling_ocr_converter = DocumentConverter(
                format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=options)}
            )
        return self._docling_ocr_converter

    def _docling_ocr_tables(
        self, path: str, pages: set[int], should_cancel: Callable[[], bool] = lambda: False
    ) -> dict[int, list[_RawBlock]]:
        """Table cells from scanned pages. Tesseract alone drops most rating-scale grids."""
        import gc

        from docling_core.types.doc import TableItem

        out: dict[int, list[_RawBlock]] = {}
        ordered = sorted(pages)
        batches: list[tuple[int, int]] = []
        for page in ordered:
            if batches and page == batches[-1][1] + 1 and page - batches[-1][0] < self.docling_batch_pages:
                batches[-1] = (batches[-1][0], page)
            else:
                batches.append((page, page))
        converter = self._ocr_table_converter()
        for start, end in batches:
            if should_cancel():
                raise JobCancelled()
            result = converter.convert(path, raises_on_error=True, page_range=(start, end))
            for item, _level in result.document.iterate_items():
                if not isinstance(item, TableItem):
                    continue
                prov = getattr(item, "prov", None) or []
                if not prov:
                    continue
                page_no = int(prov[0].page_no)
                if page_no not in pages:
                    continue
                table = _docling_table(item, result.document)
                if table["rows"] or table["header"]:
                    text = "\n".join(" | ".join(r) for r in [table["header"], *table["rows"]] if r)
                    bbox = prov[0].bbox
                    box = (float(bbox.l), float(bbox.t), float(bbox.r), float(bbox.b)) if bbox is not None else None
                    out.setdefault(page_no, []).append(_RawBlock(BlockKind.TABLE, text, page_no, None, box, table))
            del result
            gc.collect()
        return out

    def _docling_blocks(
        self, path: str, pages: set[int], should_cancel: Callable[[], bool] = lambda: False
    ) -> dict[int, list[_RawBlock]]:
        """Convert native pages in bounded batches: memory stays flat for long documents and the
        job lease is refreshed (via should_cancel) between batches."""
        import gc

        out: dict[int, list[_RawBlock]] = {}
        ordered = sorted(pages)
        batches: list[tuple[int, int]] = []
        for page in ordered:
            if batches and page == batches[-1][1] + 1 and page - batches[-1][0] < self.docling_batch_pages:
                batches[-1] = (batches[-1][0], page)
            else:
                batches.append((page, page))
        for start, end in batches:
            if should_cancel():
                raise JobCancelled()
            result = self._converter().convert(path, raises_on_error=True, page_range=(start, end))
            self._collect_docling(result.document, pages, out)
            del result
            gc.collect()
        return out

    def _collect_docling(self, doc: Any, pages: set[int], out: dict[int, list[_RawBlock]]) -> None:
        from docling_core.types.doc import DocItemLabel, SectionHeaderItem, TableItem, TextItem

        skip = {DocItemLabel.PAGE_HEADER, DocItemLabel.PAGE_FOOTER}
        for item, _level in doc.iterate_items():
            prov = getattr(item, "prov", None) or []
            if not prov:
                continue
            page_no = int(prov[0].page_no)
            label = getattr(item, "label", None)
            if page_no not in pages:
                continue
            if label in skip:
                text = clean_source_text(getattr(item, "text", "") or "")
                if page_no == 1 and label == DocItemLabel.PAGE_HEADER and sum(ch.isalpha() for ch in text) >= 8:
                    bbox = prov[0].bbox
                    box = (float(bbox.l), float(bbox.t), float(bbox.r), float(bbox.b)) if bbox is not None else None
                    out.setdefault(page_no, []).append(_RawBlock(BlockKind.PARAGRAPH, text, page_no, None, box))
                continue
            bbox = prov[0].bbox
            box = (float(bbox.l), float(bbox.t), float(bbox.r), float(bbox.b)) if bbox is not None else None
            if isinstance(item, TableItem):
                table = _docling_table(item, doc)
                if table["rows"] or table["header"]:
                    text = "\n".join(" | ".join(r) for r in [table["header"], *table["rows"]] if r)
                    out.setdefault(page_no, []).append(_RawBlock(BlockKind.TABLE, text, page_no, None, box, table))
                continue
            if not isinstance(item, TextItem):
                continue
            text = clean_source_text(item.text or "")
            if not text:
                continue
            label = item.label
            blocks = out.setdefault(page_no, [])
            is_header = isinstance(item, SectionHeaderItem) or label in (
                DocItemLabel.TITLE,
                DocItemLabel.SECTION_HEADER,
            )
            merged = len(text) > 120 and (_EMBEDDED_HEADING.search(text, 1) or _BODY_START.search(text))
            if is_header and not merged:
                kind, heur_level = _classify_line(text)
                level = heur_level if kind is BlockKind.HEADING and heur_level else int(getattr(item, "level", 1) or 1)
                _append_heading(blocks, text, page_no, level, box)
            elif (is_header or label == DocItemLabel.TEXT) and merged:
                for kind, level, piece in split_merged_structure(text):
                    if kind is BlockKind.HEADING:
                        _append_heading(blocks, piece, page_no, level or 1, box)
                    else:
                        blocks.append(_RawBlock(kind, piece, page_no, None, box))
            elif label == DocItemLabel.LIST_ITEM:
                marker = str(getattr(item, "marker", "") or "").strip()
                if marker and marker not in ("-", "•", "·") and not text.startswith(marker):
                    text = f"{marker} {text}"  # keep legal clause numbering (e.g. "2.", "3)")
                out.setdefault(page_no, []).append(_RawBlock(BlockKind.LIST_ITEM, text, page_no, None, box))
            elif label == DocItemLabel.CAPTION:
                out.setdefault(page_no, []).append(_RawBlock(BlockKind.CAPTION, text, page_no, None, box))
            else:
                kind, level = _classify_line(text)
                out.setdefault(page_no, []).append(_RawBlock(kind, text, page_no, level, box))

    # ------------------------------------------------------------------ native: pdfium fallback
    def _pdfium_blocks(self, probes: list[_PageProbe]) -> dict[int, list[_RawBlock]]:
        native = [p for p in probes if p.route is PageMethod.NATIVE]
        line_pages: Counter[str] = Counter()
        for p in native:
            for line in {ln.strip() for ln in p.native_text.splitlines() if ln.strip()}:
                line_pages[line] += 1
        repeated = {ln for ln, c in line_pages.items() if len(native) >= 4 and c >= max(3, len(native) // 2)}
        return {p.number: _pdfium_page_blocks(p, repeated) for p in native}

    # ------------------------------------------------------------------ OCR
    def _ocr_page(
        self, path: str, probe: _PageProbe, *, dpi: int, languages: str
    ) -> tuple[ExtractedPage, list[_RawBlock]]:
        if shutil.which("tesseract") is None:
            page = ExtractedPage(
                page_number=probe.number,
                method=PageMethod.OCR,
                text="",
                printed_label=probe.label,
                quality=probe.quality,
                warnings=("ocr_engine_missing",),
                needs_review=True,
            )
            return page, []
        image = self._render(path, probe.number, dpi)
        with tempfile.TemporaryDirectory(prefix="ocr-") as tmp:
            img_path = os.path.join(tmp, "page.png")
            image.save(img_path)
            try:
                proc = subprocess.run(  # noqa: S603 - fixed argv, no shell
                    ["tesseract", img_path, "stdout", "-l", languages, "--psm", "3", "--dpi", str(dpi), "tsv"],
                    capture_output=True,
                    timeout=self.ocr_timeout,
                    check=False,
                    env={**os.environ, "OMP_THREAD_LIMIT": "1"},
                )
            except subprocess.TimeoutExpired:
                page = ExtractedPage(
                    page_number=probe.number,
                    method=PageMethod.OCR,
                    text="",
                    printed_label=probe.label,
                    quality=probe.quality,
                    warnings=("ocr_timeout",),
                    needs_review=True,
                )
                return page, []
        if proc.returncode != 0:
            err = proc.stderr.decode("utf-8", "replace")[:300]
            raise PermanentJobError(f"Tesseract failed: {err}", code="ocr_failed")
        paragraphs, confidences = _parse_tsv(proc.stdout.decode("utf-8", "replace"))
        blocks: list[_RawBlock] = []
        for text in paragraphs:
            kind, level = _classify_line(text)
            blocks.append(_RawBlock(kind, text, probe.number, level))
        mean_conf = sum(confidences) / len(confidences) if confidences else 0.0
        joined = "\n\n".join(b.text for b in blocks)
        quality = dict(probe.quality)
        quality.update(
            {
                "ocr_mean_confidence": round(mean_conf, 1),
                "ocr_words": float(len(confidences)),
                "ocr_armenian_ratio": round(armenian_ratio(joined), 3),
                "ocr_dpi": float(dpi),
            }
        )
        warnings = [f"ocr_route:{probe.reason}"]
        needs_review = False
        if not blocks and probe.ink_ratio >= 0.0005:
            warnings.append("ocr_no_text")
            needs_review = True
        elif mean_conf < self.ocr_min_conf:
            warnings.append("ocr_low_confidence")
            needs_review = True
        page = ExtractedPage(
            page_number=probe.number,
            method=PageMethod.OCR,
            text=joined,
            printed_label=probe.label or _printed_label(joined),
            quality=quality,
            warnings=tuple(warnings),
            needs_review=needs_review,
        )
        return page, blocks

    def _render(self, path: str, number: int, dpi: int) -> Image.Image:
        with PDFIUM_LOCK:
            pdf = pdfium.PdfDocument(path)
            try:
                page = pdf[number - 1]
                w, h = page.get_size()
                scale = dpi / 72
                if (w * scale) * (h * scale) > self.ocr_max_pixels:
                    scale = (self.ocr_max_pixels / (w * h)) ** 0.5
                image = page.render(scale=scale).to_pil().convert("L")
                page.close()
            finally:
                pdf.close()
        return image


# ---------------------------------------------------------------------------- helpers


def _ink_ratio(image: Image.Image) -> float:
    hist = image.histogram()
    dark = sum(hist[:220])
    total = sum(hist) or 1
    return dark / total if ImageStat.Stat(image).mean[0] < 254.5 else 0.0


def _append_heading(
    blocks: list[_RawBlock], text: str, page: int, level: int, box: tuple[float, float, float, float] | None
) -> None:
    prev = blocks[-1] if blocks else None
    if (
        prev is not None
        and prev.kind is BlockKind.HEADING
        and _HEADING_CHAPTER.match(prev.text)
        and not _HEADING_CHAPTER.match(text)
        and not _HEADING_ARTICLE.match(text)
    ):
        prev.text = f"{prev.text} {text}"  # chapter number + chapter title
        return
    blocks.append(_RawBlock(BlockKind.HEADING, text, page, level, box))


_EMBEDDED_HEADING = re.compile(r"(?:(?<=\s)|^)(?=Հոդված\s+\d+[\.\d]*\.|Գ\s*Լ\s*ՈՒ\s*Խ\s*\d+|ԳԼՈՒԽ\s*\d+)")
_BODY_START = re.compile(r"\s(?=\d+[\.\)]\s)")


def split_merged_structure(text: str) -> list[tuple[BlockKind, int | None, str]]:
    """Split a layout block in which chapter/article headings were merged with body text.

    Layout models sometimes return "Հոդված 2. Վերնագիր 1. Առաջին կետ..." as one block. Headings are
    separated at Armenian legal markers; numbered body text after a heading becomes a paragraph.
    """
    pieces = [p.strip() for p in _EMBEDDED_HEADING.split(text) if p.strip()]
    if len(pieces) <= 1 and not (_HEADING_ARTICLE.match(text) or _HEADING_CHAPTER.match(text)):
        return [(*_classify_line(text), text)]
    out: list[tuple[BlockKind, int | None, str]] = []
    for piece in pieces:
        if _HEADING_CHAPTER.match(piece):
            words = piece.split()
            n = 0
            while n < len(words) and (words[n].isupper() or words[n].isdigit()):
                n += 1
            head, body = " ".join(words[:n]), " ".join(words[n:])
            out.append((BlockKind.HEADING, 1, head or piece))
        elif article := _HEADING_ARTICLE.match(piece):
            m = _BODY_START.search(piece, article.end())  # skip the article's own number
            head, body = (piece[: m.start()], piece[m.start() :]) if m else (piece, "")
            if len(head) > 250:
                out.append((BlockKind.PARAGRAPH, None, piece))
                continue
            out.append((BlockKind.HEADING, 2, head.strip()))
        else:
            head, body = "", piece
        for item in (s.strip() for s in _BODY_START.split(body)) if body else ():
            if item:
                kind, _level = _classify_line(item)
                out.append((BlockKind.LIST_ITEM if kind is BlockKind.LIST_ITEM else BlockKind.PARAGRAPH, None, item))
    return out


def _pdfium_page_blocks(p: _PageProbe, repeated: set[str]) -> list[_RawBlock]:
    """Line-based paragraph/heading reconstruction for one native page (pdfium fallback)."""
    blocks: list[_RawBlock] = []
    para: list[str] = []

    def flush() -> None:
        if para:
            blocks.append(_RawBlock(BlockKind.PARAGRAPH, "\n".join(para), p.number))
            para.clear()

    for line in (ln.strip() for ln in clean_source_text(p.native_text).split("\n")):
        if not line or line in repeated or _PAGE_NUMBER.match(line):
            flush()
            continue
        kind, level = _classify_line(line)
        if kind is BlockKind.HEADING:
            flush()
            if (
                blocks
                and blocks[-1].kind is BlockKind.HEADING
                and blocks[-1].heading_level == level
                and not _HEADING_CHAPTER.match(line)
                and not _HEADING_ARTICLE.match(line)
            ):
                blocks[-1].text = f"{blocks[-1].text} {line}"
            else:
                blocks.append(_RawBlock(BlockKind.HEADING, line, p.number, level))
            continue
        if (
            not para
            and blocks
            and blocks[-1].kind is BlockKind.HEADING
            and blocks[-1].heading_level == 2
            and not blocks[-1].text.endswith(_TERMINAL)
            and line[:1].islower()
            and not _NUMBERED.match(line)
        ):
            blocks[-1].text = f"{blocks[-1].text} {line}"  # wrapped article title
            continue
        if _NUMBERED.match(line) and para:
            flush()
        para.append(line)
        if line.endswith(_TERMINAL):
            flush()
    flush()
    return blocks


def _printed_label(text: str) -> str | None:
    lines = [ln.strip() for ln in text.strip().splitlines() if ln.strip()]
    for line in (lines[:1] + lines[-1:]) if lines else []:
        m = _PAGE_NUMBER.match(line)
        if m:
            return m.group(1)
    return None


def _classify_line(text: str) -> tuple[BlockKind, int | None]:
    first = text.strip().split("\n", 1)[0]
    if _HEADING_CHAPTER.match(first) and len(first) < 120:
        return BlockKind.HEADING, 1
    if _HEADING_ARTICLE.match(first) and len(first) < 300:
        return BlockKind.HEADING, 2
    if _is_upper_armenian(first) and len(first) < 150 and "\n" not in text.strip():
        return BlockKind.HEADING, 1
    if _NUMBERED.match(first):
        return BlockKind.LIST_ITEM, None
    return BlockKind.PARAGRAPH, None


def _parse_tsv(tsv: str) -> tuple[list[str], list[float]]:
    reader = csv.DictReader(io.StringIO(tsv), delimiter="\t", quoting=csv.QUOTE_NONE)
    lines: dict[tuple[int, int, int], list[str]] = {}
    order: list[tuple[int, int, int]] = []
    confidences: list[float] = []
    for row in reader:
        word = (row.get("text") or "").strip()
        try:
            conf = float(row.get("conf") or -1)
        except ValueError:
            conf = -1
        if not word or conf < 0:
            continue
        key = (int(row["block_num"]), int(row["par_num"]), int(row["line_num"]))
        if key not in lines:
            lines[key] = []
            order.append(key)
        lines[key].append(word)
        confidences.append(conf)
    paragraphs: dict[tuple[int, int], list[str]] = {}
    par_order: list[tuple[int, int]] = []
    for key in order:
        pk = (key[0], key[1])
        if pk not in paragraphs:
            paragraphs[pk] = []
            par_order.append(pk)
        paragraphs[pk].append(" ".join(lines[key]))
    texts = [clean_source_text("\n".join(paragraphs[pk])) for pk in par_order]
    return [t for t in texts if t], confidences


def _docling_table(item: Any, doc: Any) -> dict[str, Any]:
    grid = getattr(getattr(item, "data", None), "grid", None) or []
    rows = [[(getattr(cell, "text", "") or "").strip() for cell in row] for row in grid]
    header: list[str] = []
    if rows:
        first = grid[0]
        if all(getattr(cell, "column_header", False) for cell in first if getattr(cell, "text", "")):
            header = rows.pop(0)
    caption = ""
    try:
        caption = item.caption_text(doc) or ""
    except Exception:  # noqa: BLE001
        caption = ""
    return {"header": header, "rows": [r for r in rows if any(r)], "caption": clean_source_text(caption)}


def assign_sections(raw: list[_RawBlock]) -> list[ExtractedBlock]:
    path: list[str] = []
    blocks: list[ExtractedBlock] = []
    counters: Counter[int] = Counter()
    for b in raw:
        counters[b.page] += 1
        anchor = f"p{b.page}.b{counters[b.page]}"
        if b.kind is BlockKind.HEADING:
            level = max(1, min(b.heading_level or 1, 6))
            path = [*path[: level - 1], b.text.replace("\n", " ")]
            blocks.append(ExtractedBlock(BlockKind.HEADING, b.text, b.page, anchor, tuple(path), level, b.bbox))
            continue
        blocks.append(ExtractedBlock(b.kind, b.text, b.page, anchor, tuple(path), None, b.bbox, b.table))
    return blocks


_TESS_VERSION: str | None = None


def tesseract_version() -> str:
    global _TESS_VERSION
    if _TESS_VERSION is None:
        exe = shutil.which("tesseract")
        if exe is None:
            _TESS_VERSION = "missing"
        else:
            try:
                out = subprocess.run([exe, "--version"], capture_output=True, timeout=10, check=False)  # noqa: S603
                first = (out.stdout or out.stderr).decode("utf-8", "replace").splitlines()[0]
                _TESS_VERSION = first.replace("tesseract", "").strip() or "unknown"
            except (OSError, subprocess.TimeoutExpired, IndexError):
                _TESS_VERSION = "unknown"
    return _TESS_VERSION
