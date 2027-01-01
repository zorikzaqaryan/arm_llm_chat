import uuid

import pytest
from pydantic import ValidationError

from adapters.settings import Settings
from application.documents import derive_status, extension_of, sanitize_display_name
from application.processing import ProcessingConfig
from domain.errors import ValidationFailed
from domain.models import AuthorizedScope
from domain.permissions import ROLE_PERMISSIONS, Permission, Role, permissions_for


def test_client_role_cannot_manage_anything():
    client = ROLE_PERMISSIONS[Role.CLIENT]
    for p in (
        Permission.KB_MANAGE,
        Permission.DOCUMENT_WRITE,
        Permission.GRANT_MANAGE,
        Permission.USER_MANAGE,
        Permission.JOB_READ,
        Permission.KB_READ_ALL,
    ):
        assert p not in client
    assert Permission.KB_READ_GRANTED in client


def test_manager_read_all_is_explicit_policy():
    assert Permission.KB_READ_ALL in ROLE_PERMISSIONS[Role.MANAGER]


def test_client_uploads_require_policy_review():
    with pytest.raises(NotImplementedError):
        permissions_for(Role.CLIENT, client_uploads_enabled=True)


def test_empty_scope_means_no_documents():
    ws, user = uuid.uuid4(), uuid.uuid4()
    assert AuthorizedScope(ws, user, frozenset(), 1).is_empty
    assert AuthorizedScope(ws, user, frozenset({uuid.uuid4()}), 1, document_ids=frozenset()).is_empty
    assert not AuthorizedScope(ws, user, frozenset({uuid.uuid4()}), 1).is_empty


@pytest.mark.parametrize(
    "field, value",
    [
        ("llm_model", "qwen3.5:latest"),
        ("llm_model_base", "qwen3.5:9b-cloud"),
        ("public_signup_enabled", True),
        ("client_uploads_enabled", True),
        ("chunk_overlap_tokens", 300),
        ("llm_max_output_tokens", 8000),
        ("rrf_lexical_weight", 1.5),
        ("rag_prompt_version", "v9"),
        ("evidence_complete_document_max_chunks", 99),
        ("lexical_provider", "opensearch"),
        ("llm_tokenizer_subfolder", "../secrets"),
        ("llm_tokenizer_subfolder", "/etc"),
    ],
)
def test_invalid_settings_fail_at_startup(field, value):
    with pytest.raises(ValidationError):
        Settings(**{field: value})


def test_default_settings_are_valid_and_budget_is_positive():
    s = Settings()
    assert s.available_input_tokens == 8192 - 1024 - 256
    assert "password" not in str(s.safe_summary()).lower()
    assert s.rag_query_terms_enabled and s.rag_armenian_query_enabled and s.rag_named_precedents_enabled
    assert s.rag_named_acts_enabled
    assert s.rag_prompt_version == "v3" and s.evidence_complete_document_max_chunks == 8
    assert s.rrf_lexical_weight == 1.0 and s.lexical_trigram_enabled is False
    assert s.lexical_provider == "qdrant" and s.safe_summary()["lexical_provider"] == "qdrant"
    assert s.llm_tokenizer_subfolder == "" and s.safe_summary()["llm_tokenizer_repo"] == "Qwen/Qwen3.5-9B"
    assert Settings(llm_tokenizer_subfolder="tokenizer-compat").llm_tokenizer_subfolder == "tokenizer-compat"


def test_secrets_are_not_in_repr():
    s = Settings(postgres_app_password="super-secret-value")
    assert "super-secret-value" not in repr(s)
    assert "super-secret-value" not in str(s.safe_summary())


def test_file_env_loading(tmp_path, monkeypatch):
    from adapters import settings as mod

    secret = tmp_path / "pw"
    secret.write_text("from-file\n")
    # setenv (not delenv) so monkeypatch restores the original state after _load_file_env writes it
    monkeypatch.setenv("POSTGRES_APP_PASSWORD", "")
    monkeypatch.setenv("POSTGRES_APP_PASSWORD_FILE", str(secret))
    mod._load_file_env()
    assert Settings().postgres_app_password.get_secret_value() == "from-file"


@pytest.mark.parametrize("name", ["../../etc/passwd.pdf", "a/b\\c.pdf", "\x00evil.pdf"])
def test_display_name_never_becomes_a_path(name):
    cleaned = sanitize_display_name(name)
    assert "/" not in cleaned and "\\" not in cleaned and "\x00" not in cleaned


def test_empty_or_huge_filenames_rejected():
    with pytest.raises(ValidationFailed):
        sanitize_display_name("...")
    with pytest.raises(ValidationFailed):
        sanitize_display_name("ա" * 300 + ".pdf")


def test_extension_detection():
    assert extension_of("Պայմանագիր.PDF") == ".pdf"
    assert extension_of("noext") == ""


def test_processing_fingerprint_changes_with_pipeline_settings():
    a = ProcessingConfig("docling", "hye", 300, 360, 48, "m", "r")
    b = ProcessingConfig("docling", "hye", 300, 360, 40, "m", "r")
    assert a.fingerprint != b.fingerprint


def test_status_without_versions_is_queued():
    assert derive_status(None, None, None) == "queued"
