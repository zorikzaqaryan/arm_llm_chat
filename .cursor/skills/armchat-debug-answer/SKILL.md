---
name: armchat-debug-answer
description: Diagnoses why the Armenian document chat gave a wrong, empty or "insufficient evidence" answer, or was slow, by separating retrieval, document-state and generation causes. Use when the user reports a bad answer, missing source, abstention, error code, or slow chat response.
---

# Debug a bad or slow answer

Work top-down; stop at the first step that explains it.

## 1. The run

```bash
./scripts/agent/dbq.sh chat 5          # status, model, prompt tokens, total ms, error_code
./scripts/agent/dbq.sh sql "select details->'diagnostics', details->'timings'->'stages' from chat_runs order by created_at desc limit 1"
```

- `error_code` set: `inference_*` = LLM provider, `search_unavailable` = Qdrant/PostgreSQL (check for statement
  timeouts), `scope_changed` = access or version changed during the run.
- `diagnostics.packing_notes` with `dropped:`/`reduced:` = evidence cut by the token budget.
- Slow: look at stage `ms`; `llm_generate` is normally 80–90%. `lexical_search` is ~6 ms with
  `LEXICAL_PROVIDER=qdrant`; over 1 s means the trigram branch is on (`LEXICAL_TRIGRAM_ENABLED`) or the
  `postgres` provider runs on a large corpus.
- `search_unavailable` with readiness `lexical_index=lexical_index_missing`: run `api.cli rebuild-lexical`.

## 2. Is the document searchable?

```bash
./scripts/agent/dbq.sh doc "<part of file name>"   # must be index_status=published
./scripts/agent/dbq.sh review                       # OCR documents waiting for review are invisible to chat
```

## 3. Retrieval

```bash
docker compose -f compose.yaml -f compose.openrouter.yaml run --rm -T --no-deps api \
  python -m api.cli retrieval-diagnostic --username manager --question "<question>" --show-text
```

Shows the fused ranking with dense/lexical branch ranks. Expected passage missing from the top ~10 means a
retrieval problem: wording mismatch, a table chunk without headers, a near-duplicate document, or a period
only present in the title.

## 4. Generation

If the right passage is retrieved, the model failed: abstained, cited wrong, or invented. Compare on the same
question with another model through the harness (skill `armchat-eval`, `--generator-model`) or change the
prompt (rule `prompts`).

## Known weak spots (docs/improvements.md)

Monthly and quarterly statistics tables (lost column headers, near-identical months) and duplicate PDFs.
Client accident wording can miss the ԱՊՊԱ law: «դեպքի վայր» versus «պատահարի վայր», and a title that omits ԱՊՊԱ.
