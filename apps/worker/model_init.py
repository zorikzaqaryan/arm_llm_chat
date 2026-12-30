"""One-shot model provisioning (`docker compose run --rm model-init`). Idempotent.

1. Download pinned embedding model + generator tokenizer/chat template (+ optional reranker).
2. Download Docling layout/table models for offline parsing.
3. Wait for the inference endpoint; pull the explicit base tag; create `LLM_MODEL` with the
   configured context window. Never uses `latest`, never auto-accepts gated licenses.
4. Write config/generated/model-manifest.json with revisions, digests, hashes and licenses.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
from huggingface_hub import HfApi, hf_hub_download, snapshot_download
from huggingface_hub.errors import GatedRepoError

from adapters.settings import get_settings

log = logging.getLogger("model-init")
MANIFEST = Path(os.environ.get("MODEL_MANIFEST_PATH", "/app/config/generated/model-manifest.json"))


def _sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _hf_snapshot(repo: str, revision: str, patterns: list[str]) -> dict[str, Any]:
    try:
        local = Path(snapshot_download(repo, revision=revision, allow_patterns=patterns))
    except GatedRepoError as exc:
        raise SystemExit(f"{repo} is gated; accept its license manually on Hugging Face first") from exc
    files = {str(p.relative_to(local)): _sha(p) for p in sorted(local.rglob("*")) if p.is_file()}
    license_id = None
    try:
        card = HfApi().model_info(repo, revision=revision)
        license_id = (card.card_data or {}).get("license") if card.card_data else None
    except Exception:  # noqa: BLE001 - offline re-run: keep the previously recorded license
        license_id = None
    return {"repo": repo, "revision": revision, "license": license_id, "files": files}


def provision_hf(settings: Any) -> dict[str, Any]:
    out: dict[str, Any] = {}
    log.info("embedding model %s@%s", settings.embedding_model, settings.embedding_model_revision)
    out["embedding"] = _hf_snapshot(
        settings.embedding_model,
        settings.embedding_model_revision,
        ["*.json", "*.safetensors", "sentencepiece.bpe.model", "1_Pooling/*", "README.md"],
    )
    subfolder = settings.llm_tokenizer_subfolder or None
    log.info("generator tokenizer %s@%s (%s)", settings.llm_tokenizer_repo, settings.llm_tokenizer_revision, subfolder)
    tok: dict[str, Any] = {
        "repo": settings.llm_tokenizer_repo,
        "revision": settings.llm_tokenizer_revision,
        "subfolder": subfolder,
        "files": {},
    }
    for name in ("tokenizer.json", "tokenizer_config.json", "chat_template.jinja", "LICENSE"):
        try:
            p = Path(
                hf_hub_download(
                    settings.llm_tokenizer_repo,
                    name,
                    subfolder=None if name == "LICENSE" else subfolder,
                    revision=settings.llm_tokenizer_revision,
                )
            )
            tok["files"][name] = _sha(p)
        except Exception as exc:
            if name in ("tokenizer.json",):
                raise
            log.info("optional tokenizer file %s unavailable: %s", name, type(exc).__name__)
    out["generator_tokenizer"] = tok
    if settings.reranker_enabled:
        out["reranker"] = _hf_snapshot(
            os.environ.get("RERANKER_MODEL", "BAAI/bge-reranker-v2-m3"),
            os.environ.get("RERANKER_MODEL_REVISION", "953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e"),
            ["*.json", "*.safetensors", "sentencepiece.bpe.model"],
        )
    return out


def provision_docling() -> dict[str, Any]:
    target = os.environ.get("DOCLING_ARTIFACTS_PATH")
    if not target:
        return {"status": "skipped (DOCLING_ARTIFACTS_PATH unset)"}
    try:
        from docling.utils.model_downloader import download_models
    except ImportError:
        return {"status": "skipped (docling not installed in this image)"}
    import docling

    path = download_models(
        output_dir=Path(target),
        progress=False,
        with_layout=True,
        with_tableformer=True,
        with_code_formula=False,
        with_picture_classifier=False,
        with_easyocr=False,
        with_rapidocr=False,  # OCR is Tesseract hye, routed per page
    )
    files = sorted(str(p.relative_to(path)) for p in Path(path).rglob("*") if p.is_file())
    return {
        "status": "ok",
        "path": str(path),
        "files": len(files),
        "docling_version": getattr(docling, "__version__", None),
    }


def provision_ollama(settings: Any) -> dict[str, Any]:
    if settings.llm_provider != "ollama":
        return {"status": f"skipped (provider={settings.llm_provider}); provision the endpoint manually"}
    http = httpx.Client(base_url=settings.llm_base_url, timeout=httpx.Timeout(3600, connect=5))
    deadline = time.monotonic() + 300
    version = None
    while time.monotonic() < deadline:
        try:
            version = http.get("/api/version").json().get("version")
            break
        except (httpx.HTTPError, ValueError):
            log.info("waiting for inference endpoint …")
            time.sleep(3)
    if version is None:
        raise SystemExit("inference endpoint did not become reachable")
    names = {m.get("name") for m in http.get("/api/tags").json().get("models") or []}
    base = settings.llm_model_base
    if base not in names:
        log.info("pulling %s (this can take a long time)", base)
        resp = http.post("/api/pull", json={"model": base, "stream": False})
        if resp.status_code != 200 or resp.json().get("status") != "success":
            raise SystemExit(f"pull failed for {base}: {resp.status_code} {resp.text[:300]}")
    log.info("creating %s from %s with num_ctx=%s", settings.llm_model, base, settings.llm_context_tokens)
    resp = http.post(
        "/api/create",
        json={
            "model": settings.llm_model,
            "from": base,
            "stream": False,
            "parameters": {"num_ctx": settings.llm_context_tokens, "temperature": settings.llm_temperature},
        },
    )
    if resp.status_code != 200:
        raise SystemExit(f"create failed: {resp.status_code} {resp.text[:300]}")
    show = http.post("/api/show", json={"model": settings.llm_model}).json()
    base_show = http.post("/api/show", json={"model": base}).json()
    if show.get("remote_host") or base_show.get("remote_host"):
        raise SystemExit("refusing a cloud-backed model in local-only mode")
    digests = {m.get("name"): m.get("digest") for m in http.get("/api/tags").json().get("models") or []}
    return {
        "status": "ok",
        "ollama_version": version,
        "base_model": base,
        "base_digest": digests.get(base),
        "model": settings.llm_model,
        "model_digest": digests.get(settings.llm_model) or digests.get(f"{settings.llm_model}:latest"),
        "details": base_show.get("details"),
        "capabilities": base_show.get("capabilities"),
        "context_tokens": settings.llm_context_tokens,
        "license_excerpt": (base_show.get("license") or "")[:300],
    }


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s model-init %(message)s")
    settings = get_settings()
    manifest: dict[str, Any] = {"generated_at": datetime.now(UTC).isoformat(timespec="seconds")}
    try:
        manifest["huggingface"] = provision_hf(settings)
        manifest["docling"] = provision_docling()
        manifest["generator"] = provision_ollama(settings)
    except SystemExit as exc:
        log.error("%s", exc)
        return 1
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    log.info("manifest written to %s", MANIFEST)
    print(json.dumps({"status": "ok", "manifest": str(MANIFEST)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
