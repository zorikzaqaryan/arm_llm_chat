"""Generator adapters: native Ollama (default) and generic OpenAI-compatible.

- Native Ollama: capability discovery via /api/show, JSON-schema structured output via `format`,
  `options.num_ctx`, `think: false` where the model supports thinking control. Hidden reasoning
  fields are dropped and never persisted.
- OpenAI-compatible: sends only standard fields; structured output is used only when the operator
  declares support. If schema output is mandatory and unsupported, fail clearly (no downgrade).
"""

from __future__ import annotations

import logging
import time
from collections.abc import Sequence
from typing import Any

import httpx

from domain.errors import ServiceUnavailable
from domain.models import GenerationOptions, GenerationResult, LLMMessage, ModelCapabilities

log = logging.getLogger(__name__)

_CLOUD_MARKERS = (":cloud", "-cloud")


def _unavailable(code: str, message: str = "Լեզվական մոդելը ժամանակավորապես անհասանելի է։") -> ServiceUnavailable:
    return ServiceUnavailable(message, code=code)


class OllamaChatModel:
    def __init__(
        self, base_url: str, model: str, *, timeout_seconds: float, keep_alive: str = "30m", num_threads: int = 0
    ) -> None:
        if any(m in model.lower() for m in _CLOUD_MARKERS):
            raise ValueError("cloud model tags are prohibited")
        self.model = model
        self.keep_alive = keep_alive
        self.num_threads = num_threads
        self.http = httpx.Client(base_url=base_url, timeout=httpx.Timeout(timeout_seconds, connect=5.0))
        self._caps: ModelCapabilities | None = None
        self._caps_at = 0.0

    def capabilities(self) -> ModelCapabilities:
        if self._caps is not None and time.monotonic() - self._caps_at < 300:
            return self._caps
        try:
            show = self.http.post("/api/show", json={"model": self.model})
            tags = self.http.get("/api/tags")
        except httpx.HTTPError as exc:
            raise _unavailable("inference_unavailable") from exc
        if show.status_code == 404:
            raise _unavailable("model_missing", "Լեզվական մոդելը տեղադրված չէ։ Գործարկեք model-init։")
        if show.status_code != 200:
            raise _unavailable("inference_unavailable")
        info = show.json()
        caps = [str(c) for c in info.get("capabilities") or []]
        model_info = info.get("model_info") or {}
        ctx_len = next((int(v) for k, v in model_info.items() if k.endswith(".context_length")), None)
        details = info.get("details") or {}
        digest = None
        names = {self.model, f"{self.model}:latest"}  # Ollama tags locally created models as :latest
        for entry in (tags.json().get("models") or []) if tags.status_code == 200 else []:
            if entry.get("name") in names or entry.get("model") in names:
                digest = entry.get("digest")
        params = str(info.get("parameters") or "")
        self._caps = ModelCapabilities(
            model=self.model,
            structured_output="completion" in caps,
            thinking_control="thinking" in caps,
            context_override=True,
            context_length=ctx_len,
            digest=digest,
            quantization=details.get("quantization_level"),
            family=details.get("family"),
            raw={"capabilities": caps, "parameters": params, "remote_host": info.get("remote_host")},
        )
        if info.get("remote_host") or info.get("remote_model"):
            raise _unavailable("cloud_model_rejected", "Ամպային մոդելներն արգելված են տեղային ռեժիմում։")
        self._caps_at = time.monotonic()
        return self._caps

    def generate(self, messages: Sequence[LLMMessage], options: GenerationOptions) -> GenerationResult:
        caps = self.capabilities()
        if options.json_schema is not None and not caps.structured_output:
            raise _unavailable("structured_output_unsupported", "Մոդելը չի աջակցում կառուցվածքային պատասխաններ։")
        body: dict[str, Any] = {
            "model": self.model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "stream": False,
            "keep_alive": self.keep_alive,
            "options": {
                "temperature": options.temperature,
                "num_ctx": options.context_tokens,
                "num_predict": options.max_output_tokens,
            },
        }
        if self.num_threads:
            body["options"]["num_thread"] = self.num_threads
        if options.json_schema is not None:
            body["format"] = dict(options.json_schema)
        if caps.thinking_control:
            body["think"] = False
        started = time.monotonic()
        try:
            resp = self.http.post("/api/chat", json=body, timeout=options.timeout_seconds)
        except httpx.TimeoutException as exc:
            raise _unavailable("inference_timeout", "Լեզվական մոդելի պատասխանի ժամկետը սպառվեց։") from exc
        except httpx.HTTPError as exc:
            raise _unavailable("inference_unavailable") from exc
        if resp.status_code == 404:
            raise _unavailable("model_missing", "Լեզվական մոդելը տեղադրված չէ։")
        if resp.status_code >= 400:
            log.warning("ollama error status=%s", resp.status_code)
            raise _unavailable("inference_error")
        data = resp.json()
        message = data.get("message") or {}
        return GenerationResult(
            text=str(message.get("content") or ""),  # `thinking` is deliberately discarded
            model=str(data.get("model") or self.model),
            prompt_tokens=data.get("prompt_eval_count"),
            completion_tokens=data.get("eval_count"),
            finish_reason=data.get("done_reason"),
            duration_ms=int((time.monotonic() - started) * 1000),
            load_ms=_ns_to_ms(data.get("load_duration")),
            prompt_eval_ms=_ns_to_ms(data.get("prompt_eval_duration")),
            eval_ms=_ns_to_ms(data.get("eval_duration")),
        )

    def ping(self) -> None:
        self.capabilities()


def _ns_to_ms(value: Any) -> int | None:
    return int(value) // 1_000_000 if isinstance(value, int) else None


class OpenAICompatibleChatModel:
    def __init__(
        self,
        base_url: str,
        model: str,
        *,
        timeout_seconds: float,
        api_key: str | None,
        supports_json_schema: bool,
        extra_body: dict[str, Any] | None = None,
    ) -> None:
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self.http = httpx.Client(
            base_url=base_url.rstrip("/"), headers=headers, timeout=httpx.Timeout(timeout_seconds, connect=5.0)
        )
        self.model = model
        self.supports_json_schema = supports_json_schema
        self.extra_body = dict(extra_body or {})
        self._caps: ModelCapabilities | None = None
        self._caps_at = 0.0

    def capabilities(self) -> ModelCapabilities:
        if self._caps is not None and time.monotonic() - self._caps_at < 300:
            return self._caps
        try:
            resp = self.http.get("/v1/models")
        except httpx.HTTPError as exc:
            raise _unavailable("inference_unavailable") from exc
        if resp.status_code != 200:
            raise _unavailable("inference_unavailable")
        ids = [m.get("id") for m in resp.json().get("data") or []]
        if self.model not in ids:
            raise _unavailable("model_missing", "Լեզվական մոդելը տեղադրված չէ։")
        self._caps = ModelCapabilities(
            model=self.model,
            structured_output=self.supports_json_schema,
            thinking_control=False,
            context_override=False,
            context_length=None,
        )
        self._caps_at = time.monotonic()
        return self._caps

    def generate(self, messages: Sequence[LLMMessage], options: GenerationOptions) -> GenerationResult:
        if options.json_schema is not None and not self.supports_json_schema:
            raise _unavailable("structured_output_unsupported", "Մոդելը չի աջակցում կառուցվածքային պատասխաններ։")
        body: dict[str, Any] = {
            **self.extra_body,
            "model": self.model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "temperature": options.temperature,
            "max_tokens": options.max_output_tokens,
            "stream": False,
        }
        if options.json_schema is not None:
            body["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "answer", "schema": dict(options.json_schema), "strict": True},
            }
        started = time.monotonic()
        try:
            resp = self.http.post("/v1/chat/completions", json=body, timeout=options.timeout_seconds)
        except httpx.TimeoutException as exc:
            raise _unavailable("inference_timeout") from exc
        except httpx.HTTPError as exc:
            raise _unavailable("inference_unavailable") from exc
        if resp.status_code >= 400:
            # 402 = no credit, 429 = rate limit; the body may echo the prompt, so it is not logged.
            retry_after = resp.headers.get("retry-after")
            log.warning("llm provider error status=%s retry_after=%s", resp.status_code, retry_after)
            raise _unavailable("inference_error")
        data = resp.json()
        choice = (data.get("choices") or [{}])[0]
        usage = data.get("usage") or {}
        return GenerationResult(
            text=str((choice.get("message") or {}).get("content") or ""),
            model=str(data.get("model") or self.model),
            prompt_tokens=usage.get("prompt_tokens"),
            completion_tokens=usage.get("completion_tokens"),
            finish_reason=choice.get("finish_reason"),
            duration_ms=int((time.monotonic() - started) * 1000),
        )

    def ping(self) -> None:
        self.capabilities()
