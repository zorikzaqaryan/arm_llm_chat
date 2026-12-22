---
name: armchat-local-generator
description: Serves a Qwen3.5-family Hugging Face generator (Ayb via vLLM on NVIDIA or MLX on Mac), points the Armenian chat at it with the matching tokenizer, and measures held-out answer accuracy. Use when the user asks to run Ayb, a local HF model, switch off OpenRouter, or document how other agents can run a custom generator.
---

# Run a local Hugging Face generator

Full runbook: [docs/operations.md](../../../docs/operations.md#local-hugging-face-generators).

```
- [ ] 1. Auth + tokenizer   - [ ] 2. Serve   - [ ] 3. Point chat   - [ ] 4. Evaluate   - [ ] 5. Record / restore
```

1. **Auth + tokenizer.** Gated repos: `.venv/bin/hf auth login`. Confirm `model_type` is Qwen3.5-family.
   Pin `LLM_TOKENIZER_REPO`/`REVISION` to **that checkpoint** (Ayb ≠ stock `Qwen/Qwen3.5-9B` — 2,558
   extra Armenian tokens). Seed the tokenizer into the Docker HF cache if the api is hub-offline.
2. **Serve.** NVIDIA: `vllm serve …` (≥0.20) as on the model card. Mac: MLX
   `python -m mlx_lm server --model .cache/ayb-0.5-9b --port 8080 --chat-template-args '{"enable_thinking":false}'`.
   Do not use Ollama for Ayb (garbled Armenian).
3. **Point chat.** `compose.ayb-mlx.yaml` (Mac) or OpenAI-compatible settings for vLLM; thinking off;
   `LLM_OPENAI_SUPPORTS_JSON_SCHEMA=true`. `status.sh` → `chat=ok`.
4. **Evaluate.** `EVAL_AYB_MLX=1 ./scripts/eval-qa.sh evaluate --split heldout --language hy …`
   (skill `armchat-eval`). Compare to OpenRouter baseline in `evaluation/results/INDEX.md`.
5. **Record / restore.** Copy reports, `results_index.py`, `docs/improvements.md` §0. Restore OpenRouter
   + `Qwen/Qwen3.5-9B` tokenizer with `./scripts/up-openrouter.sh`.

License note: Ayb is CC BY-NC 4.0 — fine for evaluation, not for commercial serving.
