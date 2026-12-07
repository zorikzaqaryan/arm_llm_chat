---
name: armchat-add-setting
description: Adds a new configuration setting to the Armenian document chat end to end (Settings, wiring, .env.example, safe_summary, tests, docs). Use when introducing an environment variable, tunable, feature flag or threshold.
---

# Add a setting

1. `packages/adapters/settings.py`: add a typed field with bounds and a one-line comment on why the default:
   ```python
   # Lexical weight in dense/lexical fusion; 0.3 measured best on the FSM corpus.
   rrf_lexical_weight: float = Field(default=0.3, ge=0.0, le=1.0)
   ```
   Cross-field checks go in `_check_combinations`.
2. If it changes answers or retrieval, add it to `safe_summary()`: it is stored with every chat run and
   evaluation report.
3. Pass it where it is used through `packages/adapters/wiring.py` (for example a field on `RagSettings`,
   `JobSettings` or `ChatSettings` with a default). Core packages never read settings directly.
4. `.env.example`: add `NAME=default` with a short comment next to related settings.
5. Tests in `tests/unit/test_policy_and_settings.py`: assert the default, and add an invalid value to
   `test_invalid_settings_fail_at_startup`.
6. Docs: operator-facing settings go in `docs/operations.md`.
7. `.venv/bin/ruff check packages apps tests && .venv/bin/mypy && .venv/bin/pytest -q tests/unit`, then
   `python3 scripts/agent/codemap.py` if public symbols changed, then deploy (skill `armchat-deploy`).

Secrets: type `SecretStr`, provide them as `NAME_FILE` pointing to `./secrets/*.txt`, never in `.env.example`.
