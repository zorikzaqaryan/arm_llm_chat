# Evaluation results index

## FSM kit (current corpus, since 2026-12-30)

Score: full 1, partial 0.5, wrong or critical 0. `oracle` gives the model the right text, `e2e` is the real
chat. Never average the two datasets. Comparisons with significance tests: `kit_compare_*.md`.

| Report | Generator | Dataset | Mode | Items | Score | Correct | Grounded | Critical | p50 s | USD/1000 | Date |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `kit_e2e-fresh-client-hy-p2-qwen3_6-27b.json` | qwen3.6:27b | fresh_client.jsonl | e2e | 61 | 0.672 | 0.508 | 0.475 | 9 | 70.960 | – | 2027-01-01 |
| `kit_e2e-lookup-misses-14-final-qwen3_6-27b.json` | qwen3.6:27b | lookup_misses_14.jsonl | e2e | 14 | 0.714 | 0.643 | 0.643 | 0 | 73.000 | – | 2027-01-01 |
| `kit_e2e-lookup-random-100-p2-qwen3_6-27b.json` | qwen3.6:27b | lookup_random_100_p2.jsonl | e2e | 100 | 0.895 | 0.860 | 0.850 | 1 | 58.410 | – | 2027-01-01 |
| `kit_e2e-lookup-random-200-qwen3_6-27b.json` | qwen3.6:27b | lookup_random_200.jsonl | e2e | 200 | 0.927 | 0.885 | 0.870 | 2 | 66.860 | – | 2027-01-02 |
| `kit_retrieval-lookup-random-200.json` | None | lookup_random_200.jsonl | retrieval | 0 | – | – | – | None | – | – | 2027-01-01 |
| `kit_e2e-lookup-qwen4-max.json` | qwen4-max | lookup_sample.jsonl | e2e | 120 | 0.879 | 0.867 | 0.867 | 0 | 6.180 | 13.700 | 2026-12-30 |
| `kit_e2e-lookup-qwen3_8-flash.json` | qwen3.8-flash | lookup_sample.jsonl | e2e | 120 | 0.838 | 0.808 | 0.800 | 2 | 4.460 | 1.340 | 2026-12-30 |
| `kit_e2e-lookup-qwen3_6-27b.json` | qwen3.6-27b | lookup_sample.jsonl | e2e | 120 | 0.800 | 0.767 | 0.758 | 2 | 3.330 | 4.540 | 2026-12-30 |
| `kit_e2e-lookup-qwen3_8-27b.json` | qwen3.8-27b | lookup_sample.jsonl | e2e | 120 | 0.787 | 0.742 | 0.733 | 2 | 2.560 | 1.100 | 2026-12-30 |
| `kit_e2e-lookup-qwen3_6-35b-a3b.json` | qwen3.6-35b-a3b | lookup_sample.jsonl | e2e | 120 | 0.779 | 0.767 | 0.750 | 2 | 2.120 | 1.200 | 2026-12-30 |
| `kit_e2e-lookup-qwen4-35b-a3b.json` | qwen4-35b-a3b | lookup_sample.jsonl | e2e | 120 | 0.779 | 0.742 | 0.717 | 4 | 2.780 | 0.620 | 2026-12-30 |
| `kit_e2e-lookup-qwen3_5-27b.json` | qwen3.5-27b | lookup_sample.jsonl | e2e | 120 | 0.758 | 0.742 | 0.742 | 1 | 7.240 | 3.270 | 2026-12-30 |
| `kit_e2e-lookup-qwen3_5-35b-a3b.json` | qwen3.5-35b-a3b | lookup_sample.jsonl | e2e | 120 | 0.713 | 0.708 | 0.683 | 1 | 2.650 | 1.400 | 2026-12-30 |
| `kit_e2e-lookup-qwen3_5-9b.json` | qwen3.5-9b | lookup_sample.jsonl | e2e | 120 | 0.654 | 0.583 | 0.542 | 17 | 6.240 | 0.740 | 2026-12-30 |
| `kit_e2e-scenarios-hy-p2-qwen3_6-27b.json` | qwen3.6:27b | scenarios.jsonl | e2e | 65 | 0.869 | 0.800 | 0.800 | 0 | 67.430 | – | 2027-01-01 |
| `kit_e2e-qwen4-max.json` | qwen4-max | scenarios.jsonl | e2e | 72 | 0.778 | 0.708 | 0.694 | 1 | 8.800 | 14.860 | 2026-12-30 |
| `kit_e2e-qwen3_5-27b.json` | qwen3.5-27b | scenarios.jsonl | e2e | 72 | 0.694 | 0.653 | 0.611 | 2 | 9.160 | 3.620 | 2026-12-30 |
| `kit_e2e-qwen4-35b-a3b.json` | qwen4-35b-a3b | scenarios.jsonl | e2e | 72 | 0.694 | 0.611 | 0.569 | 4 | 3.350 | 0.680 | 2026-12-30 |
| `kit_e2e-qwen3_6-27b.json` | qwen3.6-27b | scenarios.jsonl | e2e | 72 | 0.688 | 0.611 | 0.583 | 4 | 2.830 | 5.000 | 2026-12-30 |
| `kit_e2e-qwen3_8-27b.json` | qwen3.8-27b | scenarios.jsonl | e2e | 72 | 0.688 | 0.639 | 0.625 | 3 | 2.770 | 1.430 | 2026-12-30 |
| `kit_e2e-qwen3_8-flash.json` | qwen3.8-flash | scenarios.jsonl | e2e | 72 | 0.688 | 0.611 | 0.583 | 3 | 5.240 | 1.400 | 2026-12-30 |
| `kit_e2e-qwen3_5-397b-a17b.json` | qwen3.5-397b-a17b | scenarios.jsonl | e2e | 72 | 0.660 | 0.583 | 0.542 | 5 | 5.580 | 5.770 | 2026-12-30 |
| `kit_e2e-qwen3_5-9b.json` | qwen3.5-9b | scenarios.jsonl | e2e | 72 | 0.618 | 0.528 | 0.458 | 9 | 5.120 | 0.750 | 2026-12-30 |
| `kit_e2e-qwen3_5-35b-a3b.json` | qwen3.5-35b-a3b | scenarios.jsonl | e2e | 72 | 0.604 | 0.556 | 0.500 | 3 | 2.770 | 1.430 | 2026-12-30 |
| `kit_e2e-qwen3_6-35b-a3b.json` | qwen3.6-35b-a3b | scenarios.jsonl | e2e | 72 | 0.604 | 0.528 | 0.514 | 5 | 1.940 | 1.320 | 2026-12-30 |
| `kit_e2e-ayb.json` | ayb-0.5-9b | scenarios.jsonl | e2e | 72 | 0.500 | 0.347 | 0.333 | 12 | 23.140 | – | 2026-12-30 |
| `kit_oracle-qwen4-max.json` | qwen4-max | scenarios.jsonl | oracle | 64 | 0.953 | 0.922 | 0.922 | 0 | 6.960 | 5.770 | 2026-12-30 |
| `kit_oracle-qwen4-35b-a3b.json` | qwen4-35b-a3b | scenarios.jsonl | oracle | 64 | 0.906 | 0.828 | 0.812 | 0 | 2.460 | 0.280 | 2026-12-30 |
| `kit_oracle-qwen3_5-27b.json` | qwen3.5-27b | scenarios.jsonl | oracle | 64 | 0.891 | 0.812 | 0.812 | 1 | 6.910 | 1.820 | 2026-12-30 |
| `kit_oracle-qwen3_6-27b.json` | qwen3.6-27b | scenarios.jsonl | oracle | 64 | 0.883 | 0.781 | 0.766 | 1 | 1.940 | 2.150 | 2026-12-30 |
| `kit_oracle-qwen3_8-flash.json` | qwen3.8-flash | scenarios.jsonl | oracle | 64 | 0.883 | 0.781 | 0.781 | 1 | 3.870 | 0.500 | 2026-12-30 |
| `kit_oracle-qwen3_8-27b.json` | qwen3.8-27b | scenarios.jsonl | oracle | 64 | 0.844 | 0.750 | 0.750 | 2 | 1.600 | 0.960 | 2026-12-30 |
| `kit_oracle-qwen3_6-35b-a3b.json` | qwen3.6-35b-a3b | scenarios.jsonl | oracle | 64 | 0.820 | 0.688 | 0.688 | 2 | 1.560 | 0.570 | 2026-12-30 |
| `kit_oracle-qwen3_5-397b-a17b.json` | qwen3.5-397b-a17b | scenarios.jsonl | oracle | 64 | 0.812 | 0.672 | 0.656 | 3 | 3.750 | 2.400 | 2026-12-30 |
| `kit_oracle-qwen3_5-9b.json` | qwen3.5-9b | scenarios.jsonl | oracle | 64 | 0.742 | 0.656 | 0.625 | 8 | 2.790 | 0.230 | 2026-12-30 |
| `kit_oracle-qwen3_5-35b-a3b.json` | qwen3.5-35b-a3b | scenarios.jsonl | oracle | 64 | 0.695 | 0.578 | 0.578 | 4 | 2.540 | 0.630 | 2026-12-30 |

## Earlier corpus (documents removed 2026-12-30, not comparable)

Generated by `python3 scripts/agent/results_index.py`. Accuracy: correct 1, partial 0.5. R@10: hybrid
retrieval of the evidence chunk. `lex_w`: RRF lexical weight in that run; `lex`: keyword search provider.
Details: the `.md` next to each report (headline at the top). Do not read the `.json` files whole; use
`jq` for single fields.

| Report | Generator | Items | Accuracy | Fully correct | Answered | Faithful | R@10 | p50 s | lex_w | lex | Date |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `cmp2_hy_heldout_qwen_qwen3_5-27b.json` | qwen/qwen3.5-27b | 76 | 0.640 | 0.560 | 0.747 | 0.750 | 0.787 | 6.970 | 0.3 | postgres | 2026-12-07 |
| `cmp2_hy_heldout_qwen_qwen3_5-35b-a3b.json` | qwen/qwen3.5-35b-a3b | 76 | 0.633 | 0.573 | 0.733 | 0.782 | 0.787 | 3.530 | 0.3 | postgres | 2026-12-06 |
| `cmp2_hy_heldout_qwen_qwen3_5-397b-a17b.json` | qwen/qwen3.5-397b-a17b | 76 | 0.647 | 0.613 | 0.707 | 0.811 | 0.787 | 6.670 | 0.3 | postgres | 2026-12-07 |
| `cmp3_hy_heldout_35b_venice_alibaba.json` | qwen/qwen3.5-35b-a3b | 76 | 0.627 | 0.573 | 0.733 | 0.800 | 0.787 | 2.580 | 0.3 | postgres | 2026-12-07 |
| `cmp_hy_heldout_35b_qdrant_2026-12-16.json` | qwen/qwen3.5-35b-a3b | 76 | 0.627 | 0.560 | 0.760 | 0.807 | 0.787 | 3.060 | 0.3 | qdrant | 2026-12-16 |
| `cmp_hy_heldout_ayb-0.5-9b_mlx.json` | /Users/zorikzakaryan/Documents/PROJECTS/ARMENIAN_LLM_CHAT/.cache/ayb-0.5-9b | 76 | 0.700 | 0.680 | 0.960 | 0.667 | 0.787 | 11.090 | 0.3 | qdrant | 2026-12-16 |
| `cmp_hy_heldout_deepseek_deepseek-v4-flash.json` | deepseek/deepseek-v4-flash | 76 | 0.573 | 0.560 | 0.733 | 0.782 | 0.680 | 5.280 | 1.0 | postgres | 2026-12-06 |
| `cmp_hy_heldout_google_gemini-3_1-flash-lite.json` | google/gemini-3.1-flash-lite | 76 | 0.553 | 0.520 | 0.693 | 0.865 | 0.680 | 4.310 | 1.0 | postgres | 2026-12-06 |
| `cmp_hy_heldout_qwen_qwen3_6-flash.json` | qwen/qwen3.6-flash | 76 | 0.540 | 0.507 | 0.653 | 0.776 | 0.680 | 6.210 | 1.0 | postgres | 2026-12-06 |
| `lexical_qdrant_hy_heldout.json` | qwen/qwen3.5-35b-a3b | 76 | 0.673 | 0.627 | 0.747 | 0.893 | 0.787 | 2.650 | 0.3 | qdrant | 2026-12-07 |
| `qa_fsm_laws_v1_qwen35-35b-a3b_searchfix.json` | qwen/qwen3.5-35b-a3b | 488 | 0.621 | 0.579 | 0.716 | 0.852 | 0.772 | 2.630 | 0.3 | postgres | 2026-12-07 |
| `qa_fsm_laws_v1_qwen35-9b.json` | qwen/qwen3.5-9b | 488 | 0.476 | 0.357 | 0.770 | 0.437 | 0.697 | 5.750 | 1.0 | postgres | 2026-12-06 |
| `qa_fsm_laws_v1_qwen35-9b_searchfix.json` | qwen/qwen3.5-9b | 488 | 0.527 | 0.390 | 0.826 | 0.435 | 0.772 | 3.320 | 0.3 | postgres | 2026-12-06 |

Other reports:

- `kit_fusion_selective.json`: legacy runner report (evaluation/runner.py)
- `pilot_v1_generation_heldout.json`: legacy runner report (evaluation/runner.py)
- `pilot_v1_retrieval.json`: legacy runner report (evaluation/runner.py)
- `retrieval_sweep_lexical_qdrant.json`: retrieval sweep, 482 items, best R@10 `dense+en_sparse+refs_en_w0.3` = 0.842
- `retrieval_sweep_qa_fsm_laws_v1.json`: retrieval sweep, 481 items, best R@10 `dense+en` = 0.817
- `sparse_tuning_round1.json`: keyword encoder tuning (evaluation/sparse_tuning.py), 482 items, best R@10 `{"b": 0.5} hybrid_w0.3` = 0.803
- `sparse_tuning_round2.json`: keyword encoder tuning (evaluation/sparse_tuning.py), 482 items, best R@10 `{"b": 0.3} hybrid_w0.3` = 0.82
