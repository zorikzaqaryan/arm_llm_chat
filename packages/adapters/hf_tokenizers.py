"""Pinned Hugging Face tokenizers (tokenizers + jinja2, no PyTorch).

- HFEmbeddingTokenizer counts embedding tokens exactly like the embedding service: role prefix
  plus special tokens. Its fingerprint must match the service's tokenizer fingerprint.
- HFChatTemplateCounter counts generator prompt tokens by rendering the model's own chat template
  (thinking disabled) and tokenizing with the generator's tokenizer. Never use the embedding
  tokenizer or a characters-per-token estimate for generation budgets.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, ClassVar

from huggingface_hub import hf_hub_download
from huggingface_hub.errors import EntryNotFoundError
from jinja2 import nodes
from jinja2.exceptions import TemplateError
from jinja2.ext import Extension
from jinja2.parser import Parser
from jinja2.sandbox import ImmutableSandboxedEnvironment
from tokenizers import Tokenizer

from domain.models import LLMMessage

QUERY_PREFIX = "query: "
PASSAGE_PREFIX = "passage: "


def _file_digest(path: str) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:16]


class HFEmbeddingTokenizer:
    def __init__(
        self,
        repo: str,
        revision: str,
        *,
        max_tokens: int = 512,
        local_files_only: bool = True,
        cache_dir: str | None = None,
    ) -> None:
        path = hf_hub_download(
            repo, "tokenizer.json", revision=revision, local_files_only=local_files_only, cache_dir=cache_dir
        )
        self._tok = Tokenizer.from_file(path)
        self._tok.no_truncation()
        self._tok.no_padding()
        self._fp = _file_digest(path)
        self._max = max_tokens

    @property
    def fingerprint(self) -> str:
        return self._fp

    @property
    def max_tokens(self) -> int:
        return self._max

    def count(self, role: str, texts: Sequence[str]) -> list[int]:
        prefix = QUERY_PREFIX if role == "query" else PASSAGE_PREFIX
        if not texts:
            return []
        encodings = self._tok.encode_batch([prefix + t for t in texts], add_special_tokens=True)
        return [len(e.ids) for e in encodings]


def _raise(message: str) -> None:
    raise TemplateError(message)


class _GenerationTag(Extension):
    """`{% generation %}…{% endgeneration %}` (Qwen3.6+ templates) marks assistant tokens for
    transformers' training masks; rendering only needs its body."""

    tags: ClassVar[set[str]] = {"generation"}

    def parse(self, parser: Parser) -> nodes.Node:
        lineno = next(parser.stream).lineno
        body = parser.parse_statements(("name:endgeneration",), drop_needle=True)
        return nodes.Scope(body, lineno=lineno)


def compile_chat_template(template: str) -> Any:
    env = ImmutableSandboxedEnvironment(trim_blocks=True, lstrip_blocks=True, extensions=[_GenerationTag])
    env.filters["tojson"] = lambda v, **kw: json.dumps(v, ensure_ascii=False, **kw)
    env.globals["raise_exception"] = _raise
    env.globals["strftime_now"] = lambda fmt: datetime.now(UTC).strftime(fmt)
    return env.from_string(template)


class HFChatTemplateCounter:
    def __init__(
        self,
        repo: str,
        revision: str,
        *,
        subfolder: str = "",
        local_files_only: bool = True,
        cache_dir: str | None = None,
    ) -> None:
        def fetch(name: str) -> str:
            return hf_hub_download(
                repo,
                name,
                subfolder=subfolder or None,
                revision=revision,
                local_files_only=local_files_only,
                cache_dir=cache_dir,
            )

        tok_path = fetch("tokenizer.json")
        self._tok = Tokenizer.from_file(tok_path)
        self._tok.no_truncation()
        template: str | None = None
        try:
            template = Path(fetch("chat_template.jinja")).read_text(encoding="utf-8")
        except (EntryNotFoundError, FileNotFoundError, OSError):
            template = json.loads(Path(fetch("tokenizer_config.json")).read_text(encoding="utf-8")).get("chat_template")
        if not template:
            raise RuntimeError(f"{repo}@{revision} has no chat template")
        self._template = compile_chat_template(template)
        self._fp = hashlib.sha256((template + _file_digest(tok_path)).encode()).hexdigest()[:16]
        self.template_sha256 = hashlib.sha256(template.encode()).hexdigest()
        self.tokenizer_sha256 = _file_digest(tok_path)

    @property
    def fingerprint(self) -> str:
        return self._fp

    def render(self, messages: Sequence[LLMMessage]) -> str:
        payload: list[dict[str, Any]] = [{"role": m.role, "content": m.content} for m in messages]
        return self._template.render(messages=payload, add_generation_prompt=True, enable_thinking=False, tools=None)

    def count_messages(self, messages: Sequence[LLMMessage]) -> int:
        return len(self._tok.encode(self.render(messages), add_special_tokens=False).ids)

    def count_text(self, text: str) -> int:
        return len(self._tok.encode(text, add_special_tokens=False).ids)
