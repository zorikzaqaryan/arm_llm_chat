"""JSON (de)serialization of immutable extraction artifacts."""

from __future__ import annotations

import json
from typing import Any

from domain.models import BlockKind, ExtractedBlock, ExtractedDocument, ExtractedPage, PageMethod

ARTIFACT_SCHEMA = 1


def dump_document(doc: ExtractedDocument) -> bytes:
    data = {
        "schema": ARTIFACT_SCHEMA,
        "mime_type": doc.mime_type,
        "engine": dict(doc.engine),
        "warnings": list(doc.warnings),
        "pages": [
            {
                "page_number": p.page_number,
                "method": p.method.value,
                "text": p.text,
                "printed_label": p.printed_label,
                "quality": dict(p.quality),
                "warnings": list(p.warnings),
                "needs_review": p.needs_review,
            }
            for p in doc.pages
        ],
        "blocks": [
            {
                "kind": b.kind.value,
                "text": b.text,
                "page": b.page,
                "anchor": b.anchor,
                "section_path": list(b.section_path),
                "heading_level": b.heading_level,
                "bbox": list(b.bbox) if b.bbox else None,
                "table": dict(b.table) if b.table else None,
            }
            for b in doc.blocks
        ],
    }
    return json.dumps(data, ensure_ascii=False).encode("utf-8")


def load_document(raw: bytes) -> ExtractedDocument:
    data: dict[str, Any] = json.loads(raw.decode("utf-8"))
    if data.get("schema") != ARTIFACT_SCHEMA:
        raise ValueError("unsupported artifact schema")
    pages = tuple(
        ExtractedPage(
            page_number=p["page_number"],
            method=PageMethod(p["method"]),
            text=p["text"],
            printed_label=p.get("printed_label"),
            quality=p.get("quality") or {},
            warnings=tuple(p.get("warnings") or ()),
            needs_review=bool(p.get("needs_review")),
        )
        for p in data["pages"]
    )
    blocks = tuple(
        ExtractedBlock(
            kind=BlockKind(b["kind"]),
            text=b["text"],
            page=b.get("page"),
            anchor=b["anchor"],
            section_path=tuple(b.get("section_path") or ()),
            heading_level=b.get("heading_level"),
            bbox=tuple(b["bbox"]) if b.get("bbox") else None,
            table=b.get("table"),
        )
        for b in data["blocks"]
    )
    return ExtractedDocument(
        mime_type=data["mime_type"],
        pages=pages,
        blocks=blocks,
        engine=data.get("engine") or {},
        warnings=tuple(data.get("warnings") or ()),
    )


def replace_page(doc: ExtractedDocument, page: ExtractedPage, page_blocks: list[ExtractedBlock]) -> ExtractedDocument:
    pages = tuple(page if p.page_number == page.page_number else p for p in doc.pages)
    before = [b for b in doc.blocks if b.page is not None and b.page < page.page_number]
    after = [b for b in doc.blocks if b.page is None or b.page > page.page_number]
    return ExtractedDocument(
        mime_type=doc.mime_type,
        pages=pages,
        blocks=tuple(before + page_blocks + after),
        engine=doc.engine,
        warnings=doc.warnings,
    )
