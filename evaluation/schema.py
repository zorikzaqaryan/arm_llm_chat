"""Evaluation dataset schema (JSONL, one item per line)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class EvalItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    question: str
    knowledge_bases: list[str] = Field(description="KB titles that define the authorized scope")
    expected_evidence: list[str] = Field(
        default_factory=list, description="verbatim substrings, any of which marks a passage as supporting evidence"
    )
    expected_pages: list[int] = Field(default_factory=list, description="1-based physical PDF pages")
    expected_section: str | None = Field(default=None, description="section/article prefix, e.g. 'Հոդված 8.'")
    acceptable_facts: list[str] = Field(default_factory=list, description="facts a correct answer must contain")
    expect_abstention: bool = False
    split: Literal["tuning", "heldout"] = "tuning"
    category: str = "fact"
    provenance: Literal["human-reviewed", "ai-drafted-unreviewed", "synthetic"] = "ai-drafted-unreviewed"
    notes: str = ""
    # Filled by evaluation.qa_generate; optional for hand-written datasets.
    language: Literal["hy", "en"] = "hy"
    document: str | None = Field(default=None, description="title of the document the item was written from")
    document_id: str | None = Field(default=None, description="source document id in the indexed workspace")
    source_chunk_ids: list[str] = Field(default_factory=list)
    reference_answer: str = ""
