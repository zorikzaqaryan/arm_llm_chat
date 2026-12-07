"""Domain/application/contracts must not import vendor SDKs or frameworks (spec section 6)."""

import ast
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2] / "packages"
FORBIDDEN = {
    "haystack",
    "qdrant_client",
    "docling",
    "docling_core",
    "streamlit",
    "ollama",
    "sqlalchemy",
    "psycopg",
    "celery",
    "redis",
    "fastapi",
    "starlette",
    "httpx",
    "torch",
    "sentence_transformers",
    "transformers",
    "tokenizers",
    "pypdfium2",
    "argon2",
    "docx",
    "huggingface_hub",
    "adapters",
    "api",
    "worker",
    "ui",
}
CORE = ["domain", "application", "contracts"]


def _imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names.add(node.module.split(".")[0])
    return names


@pytest.mark.parametrize("package", CORE)
def test_core_packages_have_no_vendor_imports(package):
    offenders = {}
    for path in (ROOT / package).rglob("*.py"):
        bad = _imports(path) & FORBIDDEN
        if bad:
            offenders[str(path.relative_to(ROOT))] = sorted(bad)
    assert offenders == {}


def test_domain_does_not_depend_on_application():
    for path in (ROOT / "domain").rglob("*.py"):
        assert "application" not in _imports(path), path
