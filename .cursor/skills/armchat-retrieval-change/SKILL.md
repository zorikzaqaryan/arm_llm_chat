---
name: armchat-retrieval-change
description: Safe workflow for changing retrieval, fusion, chunking, reranking, prompts or the generator in the Armenian document chat, with before/after measurement. Use when modifying rag.py, haystack_rag.py, lexical.py, sparse.py, qdrant_lexical.py, qdrant_index.py, chunking.py, prompts, RRF or evidence settings, or when asked to improve answer quality.
---

# Change retrieval or generation safely

```
- [ ] 1. Baseline   - [ ] 2. Change + unit tests   - [ ] 3. Deploy   - [ ] 4. Measure   - [ ] 5. Record
```

1. **Baseline.** Find the latest comparable report in `evaluation/results/INDEX.md`. If there is none for the
   current settings, run the quick check from skill `armchat-eval` before changing anything.
2. **Change.** Put pure logic in `packages/application/rag.py` (unit-testable) and only wiring in
   `packages/adapters/haystack_rag.py`. Expose tunables as settings (skill `armchat-add-setting`). Keep the
   security invariants in rule `rag-retrieval`. Run `.venv/bin/pytest -q tests/unit`.
3. **Deploy.** Skill `armchat-deploy` (backend image).
4. **Measure.**
   - Fusion or search change: `EVAL_LIVE_CODE=1 ./scripts/eval-qa.sh kit-ablation --out ...` (no LLM cost, no
     rebuild, about 2.5 min per variant on CPU embeddings, less when cached). Add a variant in
     `evaluation/kit_ablation.py`. Never choose settings on the `fresh_*` suites.
   - Anything that affects answers: `evaluate --split heldout --language hy`, then the full set if promising.
   - Chunking or extraction change: documents must be re-processed first (per-document "Reindex" or a new
     processing revision; see `docs/operations.md`), then generate a new dataset, because chunk ids change.
5. **Record.** Keep the reports (`results_index.py`), add a row to `docs/improvements.md` section 0 with
   before → after numbers, and update `.env.example` defaults.

Accept a change only if held-out accuracy does not drop and latency p50 does not rise noticeably. Keep the
measured defaults unless new data beats them: `RRF_LEXICAL_WEIGHT=1.0`, trigram off,
`LEXICAL_PROVIDER=qdrant` with the `SparseEncoder` defaults (tune with `./scripts/eval-qa.sh tune-sparse`).
