"""Processing profile: the configuration that determines extraction/chunking/embedding output.

Changing any of these values creates a new processing fingerprint, so uploads are not
deduplicated against output produced by a different pipeline.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass

CHUNKER_VERSION = "armchunk-1"
EXTRACTOR_VERSION = "extract-1"


@dataclass(frozen=True, slots=True)
class ProcessingConfig:
    pdf_extractor: str
    ocr_languages: str
    ocr_dpi: int
    chunk_target_tokens: int
    chunk_overlap_tokens: int
    embedding_model: str
    embedding_revision: str
    chunker_version: str = CHUNKER_VERSION
    extractor_version: str = EXTRACTOR_VERSION

    @property
    def fingerprint(self) -> str:
        payload = json.dumps(asdict(self), sort_keys=True).encode()
        return "proc-" + hashlib.sha256(payload).hexdigest()[:24]
