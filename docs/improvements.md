# Improvement review (2026-12-06)

Section 0 is the current measured log. Live stack on 2027-01-02: Mac native Ollama `qwen3.6:27b`,
281 published documents, 10,535 chunks, prompt v3. Sections 1–5 below are the original review of the
removed English FSM corpus (OpenRouter `qwen/qwen3.5-9b`, 149 published documents, 2,801 chunks) and
are not the current baseline. Diagrams: [architecture-diagrams.md](architecture-diagrams.md).
Harness: [evaluation.md](evaluation.md). Current work plans: [ROADMAP.md](../ROADMAP.md),
[evaluation/EVAL_ROADMAP.md](../evaluation/EVAL_ROADMAP.md).

## 0. Latest changes

### APPA hit-and-run question missed the law (2027-01-02)

A client asked whether a victim can still get ԱՊՊԱ compensation after the driver hit a person and left the scene. The live answer declined and cited only a 2016 precedent. The ԱՊՊԱ law was published in the banking knowledge base, native text, 37 pages. Articles 20, 27 and 49 were indexed. Retrieval packed eight precedent chunks. The law first appeared at fused rank 13, and article 27 at rank 77. Article 49 was outside the top 160.

The miss is wording and ranking, not a missing file. Clients say «դեպքի վայր»; the law says «պատահարի վայր». The file title and page 1 omit ԱՊՊԱ. Precedents use the client's accident language and outrank the statute. The stored PDF is also behind the current ARLIS incorporation (2026 amendments ՀՕ-104-Ն, ՀՕ-160-Ն, ՀՕ-378-Ն). Those amendments are not why this question failed: articles 20, 27 and 49 are in the local text.

The chat now searches with the law's scene wording, finds the ԱՊՊԱ law when the question uses that acronym, keeps three law passages, and pins the leaving-the-scene, unknown-vehicle and three-month application clauses. «Ապպա-2» is not treated as the law. On the original 65 Armenian scenarios, all evidence in the prompt stays 0.825. Scenario `S073` records this question. Its three gold quotes are in the prompt. On local `qwen3.6:27b`, `S073` now answers that the victim can still be paid and cites articles 27, 49 and 20. The judge scored it partial: the answer omitted that an unknown vehicle is paid only for personal injury, and it treated an insurer's failure to pay as a Guarantee Fund ground. `S048` returned to `needs_clarification`, the same partial outcome as the previous headline run. `S054` and `S062` stayed full. Headline e2e of the full scenario and `fresh_client` sets was not rerun.

### Random 200 lookup run, gold repairs, and list-item pinning (2027-01-02)

Live corpus is 281 published documents and 10,535 chunks. Dense and lexical Qdrant collections each hold 10,535 points. The evaluation manifest now stores a corpus fingerprint built from published file hashes and ordered chunk text, plus dataset SHA-256 values. Official kit runs execute preflight.

A new random 200 Armenian lookup questions, none of them from the previous two samples of 100, ran end to end on local `qwen3.6:27b` and prompt v3. This is an extractive lookup diagnostic, not the headline answer-quality score.

| Items | Score | Full | Partial | Wrong | Declined | Critical | Hybrid evidence recall@10 | All evidence in prompt | p50 s | p95 s |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 200 | 0.927 | 177 | 11 | 0 | 10 | 2 | 0.915 | 0.985 | 66.9 | 88.1 |

Report: `evaluation/results/kit_e2e-lookup-random-200-qwen3_6-27b.json`. Retrieval on the same 200: dense evidence recall@10 0.705, lexical 0.880, hybrid 0.915. Hybrid helps. Of the 23 non-full answers, 20 had the gold passage in the prompt and 3 did not.

Before that run, two lookup keys were corrected against the source: `D169-10` asks for article 1017, not 017, and `D226-09` asks for article 1168, not 168. `S035` was rewritten because the question used `8,582.19`, which is not in the 2025 No. 11 precedent; the source prints `8,582` and a loss of `417.81`. `S051` and `D100-02` stay derived: the original PDF prints 213,300, 182,500 and 28,800, and 182,500 + 28,800 = 211,300.

Prompt v4, measured only on the 23 misses, recovered 10 of them, including both critical errors. It left 7 declines. Prompt v5 recovered 3 of those 5 remaining declines and introduced a new critical error on `D277-02`, so live chat stays on prompt v3.

Page-and-item lookup questions name a decision, a page, and a list marker, and they do not quote the item text. Search finds the document and misses the item. The chat now pins the matching page chunk of the named decision. When several decisions share a number, an exact date in the opening wins over a year-only match. On all 30 such lookup questions, the gold passage is now in the prompt. The two list-item misses from the 200-run both answered fully after that pin, on prompt v3. The pin is deployed. Prompt v3 remains the live default.

Scenario retrieval is unchanged: hybrid evidence recall@10 0.833, all evidence in the prompt 0.825. Tuning lookup, 460 eligible items: hybrid evidence recall@10 0.861, all evidence in the prompt 0.996. Oracle generation and a new headline e2e of scenarios and `fresh_client` were not rerun in this pass. The previous headline scores remain 0.869 on 65 scenarios and 0.672 on 61 `fresh_client` items, with 9 critical errors on the held-out client set.

### Headline Armenian scores, lookup misses, and quote repair (2027-01-01)

Headline answer quality on local `qwen3.6:27b`, Armenian letters only, after the P2 reindex and before the later search fixes:

| Set | Items | Score | Full | Partial | Wrong | Declined | Critical | p50 s | p95 s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| scenarios | 65 | 0.869 | 52 | 8 | 1 | 4 | 0 | 67.4 | 86.7 |
| fresh_client | 61 | 0.672 | 31 | 19 | 0 | 2 | 9 | 71.0 | 89.6 |

Reports: `evaluation/results/kit_e2e-scenarios-hy-p2-qwen3_6-27b.json` and `evaluation/results/kit_e2e-fresh-client-hy-p2-qwen3_6-27b.json`. These are the current headline numbers. They were measured on prompt v3.

The 14 misses from the earlier random lookup 100 were then remeasured after these fixes. A numbered decision is no longer treated as a precedent when the quoted clause contains `դեպքի`, `գործում`, or `գործընթաց`. A pasted clause is searched and pinned into the prompt. A title question keeps the first chunks of the named decision. A named case keeps the last two chunks, because the conclusion can span them. Prompt v4 asks for the omitted blank, the case's opening subject line, and the named act even when the file name omits the number. Live chat still uses prompt v3: v4 has not been remeasured on the headline sets.

On that 14-item remeasure, prompt v4 scored 0.714: 9 full, 2 partial, 2 wrong, 1 declined, 0 critical. The original 14 were 1 critical, 2 wrong, 4 declined, and 7 partial. Still not full: `D035-02`, `D071-08`, `D122-10`, `D227-09`, `D262-03`. `D262-03` still declines even though the quoted passage is in the prompt. Scenario retrieval after the search fixes still puts all evidence in the prompt for 0.825 of answerable items, the same share as the headline run. The credit and mortgage scenario misses `S005`–`S010` are unchanged.

The three leftover lookup quotes were table readings whose word order is absent from both the PDF text layer and Docling. Their questions, answers, and quotes were rewritten to the indexed table rows. `D217-07` now asks for the exchange-rate unit `ՀՀ դրամ/ԱՄՆ դոլար`; the old key `7 դրամ` was a misread of the row number and the currency cell. Lookup validation is 2800 / 2800, and the quarantine file is empty.

The earlier count of 46 precedents without `Պահանջ-դիմում` was a phrase check. 28 of those files are DOCX and do not use that phrase; their opening subject line is indexed. Three PDF precedents also lack the phrase in the source text. Every lookup `issue` quote now has coverage of at least 0.5.

### P2 corpus, extraction, and a new local 100-question lookup run (2027-01-01)

Headings now stay in chunk source text, a first-page title is kept when extraction finds it, and scanned pages also run Docling table extraction. Regulations 8/05 and 8/07 were reviewed and published. The APPA law was added to the banking knowledge base. All 281 published documents were reindexed: 10,535 chunks.

Quote coverage after that reindex: scenarios have no unpublished gold documents; lookup has 3 remaining quote misses (`D202-10`, `D217-07`, `D262-09`); `fresh_lookup` is 120 / 120. `fresh_client` now has 61 reviewed Armenian items.

A new random 100 Armenian lookup questions, none of them from the previous 100, ran end to end on local `qwen3.6:27b`. This is an extractive lookup diagnostic, not the headline answer-quality score.

| Items | Score | Full | Partial | Wrong | Declined | Critical | Hybrid evidence recall@10 | All evidence in prompt | p50 s | p95 s |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 100 | 0.895 | 86 | 7 | 2 | 4 | 1 | 0.84 | 0.95 | 58.4 | 81.8 |

The earlier random 100 on the previous index scored 0.95. The two samples are different questions, so the scores are not a before/after pair. Report: `evaluation/results/kit_e2e-lookup-random-100-p2-qwen3_6-27b.json`.

### Local qwen3.6:27b, named acts, and eval checks (2026-12-31)

Live chat and tests now use local Ollama `qwen3.6:27b`. Ayb is not the generator. Qwen3.5 and 3.6 share one vocabulary, so the prompt tokenizer stays `Qwen/Qwen3.5-9B`.

A local timing run of 65 Armenian scenario questions, on the previous live search, took a median 61.8 s (p95 77.7 s). Twenty answers were declined. Eight of those (S058–S065) ask for facts the documents cannot contain, so declining is correct. The other twelve matched the earlier OpenRouter run of the same model: the needed passage was missing, or regulation 8/07 is still waiting for review (S026, S027).

Search changes now deployed with that model:

| Change | Why |
|---|---|
| A decision or law named by number is searched first | Lookup questions name `թիվ 118-Ն որոշում`; titles usually omit the number, the first page has it |
| The first and last chunk of one named case stay in the prompt | Conclusions and titles sit there |
| `2023 և 2024 … դեպքերը` names both years | S030 said `դեպք`, which the case parser did not treat as a case word |
| A numbered decision is not treated as a precedent | `դեպքում` and `այս դեպքի` had made decision questions decline as a missing case |

Keyword index rebuilt: `chunks_lexical_1dab8f6dc533`, 8,611 chunks.

Eval checks before the 100-question sample: D252-10 asks about unpublished regulation 8/07; D057-01 asks for a title that the extracted chunks barely contain. Those two were replaced before the run. D100-02 was also replaced then; a later check found the printed 213,300 / 182,500 / 28,800 figures in the published last chunk, so the 2,000 dram gap is arithmetic and the item stays in the kit.

### Search, prompt rules and answer check (2026-12-31)

Status: measured on `qwen3.6-27b`, **not deployed**. Held-out client questions scored higher, but critical
errors on that set rose from 3 to 7, so the change stays off the live chat. Search is measured with
`evaluation/kit_ablation.py`: share of questions with all the required evidence in the final prompt.

| Change | Where | Scenarios (64) | Lookup, tuning set (500) |
|---|---|---|---|
| Before (title already in the keyword text) | | 0.625 | 0.796 |
| Also search with the law's wording («վարկ» → «կրեդիտ») | `query_terms.legal_wording` | 0.688 | 0.798 |
| A case named by year/number is searched first | `query_terms.named_precedents`, `rag.prefer_named` | 0.672 | 0.848 |
| The best small document (up to 8 chunks) is completed | `rag.complete_document` | 0.688 | 0.798 |
| All three | | 0.766 | 0.848 |
| All three and lexical weight 0.6 → 1.0 (**chosen**) | `RRF_LEXICAL_WEIGHT` | **0.797** | **0.874** |
| The same with 10-12 passages instead of 6-8 | not chosen: prompts 34-37% longer | 0.812 | 0.900 |

Consumer credit rose from 0.167 to 0.500, insurance from 0.625 to 0.938. Average prompt size grew by about 2%.
At weight 0.6 a passage found only by keywords could not outrank any of the 40 dense hits (0.6/61 < 1/100).

Also new: the model writes an Armenian search query for questions in Latin letters (one short call, not in the
table). Russian questions are left as written: a rewritten Russian query retrieved the wrong passages. The rewrite
itself is unstable, so a Latin question can find the evidence on one run and miss it on the next. Prompt v3
forbids using another case's facts and asks for a missing decisive detail; an answer about a named case that
cites only other cases gets one repair attempt and is then declined; a named case that is not in the readable
documents is reported as missing without a model call. `SPARSE_VERSION` v2 needs `rebuild-lexical` at deployment.
Every part can be switched off: see `RAG_*` in `.env.example`.

End to end on `qwen3.6-27b`, current code against the previous chat:

| Set | Score | Critical errors | p50 |
|---|---|---|---|
| Scenarios (72) | 0.688 → 0.819 (p=0.035) | 4 → 2 | 2.83 s → 3.50 s |
| Lookup sample (120) | 0.800 → 0.842 (p=0.332) | 2 → 1 | 3.33 s → 3.14 s |
| New client questions (47) | 0.628 → 0.702 (p=0.503) | 3 → 7 | 3.77 s → 3.42 s |
| New lookups (120) | 0.783 → 0.846 (p=0.143) | 3 → 1 | 3.38 s → 3.38 s |

Lookup "after" was measured before Russian rewriting was turned off; those sets have no Russian questions.

### New corpus and FSM kit (2026-12-30)

The corpus was replaced (293 files) and the old generated dataset no longer applies. Numbers below this
subsection belong to the old corpus. Full log and benchmark table: [DATA_REIMPORT.md](../DATA_REIMPORT.md).

| Change | Where | Measured effect |
|---|---|---|
| Unselective references ignored; lexical weight 0.3 → 0.6 | `ReferenceAndSparseIndex.search`, `RRF_LEXICAL_WEIGHT` | Lookup (2,800) evidence@10 0.763 → 0.809, @5 0.695 → 0.775; scenarios (64) 0.706 → 0.703 |
| Same-text duplicates detected | migration `0002_text_duplicates` | 6 regulation copies kept out of the index |
| Docling batch 16 → 4 pages | `extract_pdf.py` | Table-heavy PDFs no longer outlast the 10-minute job lease |
| Generator benchmark, 10 Qwen models + Ayb | `evaluation/results/kit_compare_*.md` | Best self-hostable: `qwen3.6-27b` (0.688 / 0.800), tied with three others; current default 0.604 / 0.713; default not changed yet. `qwen4-max` scored higher but has no open weights |

Next, by expected gain: consumer-credit wording ("վարկ" / "կրեդիտ"), Latin-letter Armenian questions, document
title in the keyword text (offline: lookup keyword evidence@10 0.801 → 0.851).

### Implemented on 2026-12-06 (after the first review)

| Change | Where | Measured effect |
|---|---|---|
| A. Weighted fusion (lexical 0.3) and trigram branch off | `RRF_LEXICAL_WEIGHT`, `LEXICAL_TRIGRAM_ENABLED`; `application/rag.rrf_fuse`, `RankFuser`, wiring | Full 488-item run, same model: accuracy 0.476 → **0.525**, fully correct 0.357 → 0.388, false abstentions 111 → 84, hybrid R@10 0.697 → 0.771, answer time p50 5.75 s → **3.32 s**, p95 10.0 s → 7.3 s |
| B. Generator `qwen/qwen3.5-9b` → `qwen/qwen3.5-35b-a3b` (Qwen3.5 family, so the Qwen3.5 tokenizer budget stays exact) | `OPENROUTER_MODEL` in `.env`, `.env.example`, `compose.openrouter.yaml` | Full 488-item run, both with A: accuracy 0.527 → **0.621**, fully correct 0.390 → **0.579**, wrong answers 78 → **25**, faithful 0.435 → **0.852**, fluent Armenian 0.70 → 0.86, answer time p50 3.3 s → **2.6 s** (p95 7.3 → 5.5 s). Generator cost ~$0.36 → ~$0.79 per 1,000 questions |
| B2. OpenRouter provider order `["venice", "alibaba"]` (2026-12-07) | `compose.openrouter.yaml` (`OPENROUTER_PROVIDER_ORDER`) | Default routing spread requests over 7 providers: same request, median 2.6 s (Venice) to 9.1 s (DeepInfra). Pinned, 75 Armenian held-out questions: fully correct unchanged (0.573), answer time p50 3.5 s → **2.6 s**, p95 18.5 s → **4.6 s** |
| B3. Parallel answers: `LLM_MAX_CONCURRENCY` 1 → 8 in OpenRouter mode (2026-12-07) | `compose.openrouter.yaml` (`OPENROUTER_MAX_CONCURRENCY`) | Shared pipeline is thread-safe: 8 questions gave identical outcomes run sequentially and in parallel. 8 answers took 6.7 s instead of 20.9 s (3.1× throughput); single-answer time under full load +1–2 s (embedding queue). Still 1 answer at a time per user |
| C. Ingest worker on demand | `compose.yaml` (`--autoscale=1,0`), `scripts/ingest-folder.sh` (`STOP_WORKER_AFTER=1`) | Idle worker: Celery parent only, 67 MB. Ingest process forked on demand and gone ~36 s after the queue empties (verified on an isolated queue) |
| D. Retention and quick/deep reconciliation | `RECONCILE_DEEP_INTERVAL_SECONDS`, `JOB_RETENTION_DAYS`, `SESSION_RETENTION_DAYS`; `application/jobs.py`, repositories | Every 5 min: quick run (leases, lost messages, stale runs, purges). Once a day and at start: deep run (orphan scans, staging, pruning). Verified live and by a new integration test |
| E. Keyword search moved to Qdrant (2026-12-07; [scaling.md](scaling.md) recommendation 1) | `LEXICAL_PROVIDER=qdrant`; `application/sparse.py`, `adapters/qdrant_lexical.py`, `JobRunner`, `api.cli rebuild-lexical` | 482-item sweep, same corpus and run: hybrid R@10 **0.786 → 0.803**, R@1 0.326 → **0.413**, MRR 0.465 → **0.532**, R@20 0.871 → 0.902; keyword branch p50 **68 → 6 ms** (p95 212 → 15 ms). 75 Armenian held-out questions: accuracy 0.627–0.633 → 0.673, faithful 0.78–0.80 → 0.89 (within noise, no drop), answer p50 2.65 s |
| F. Local **Ayb-0.5-9B** (MLX) held-out accuracy (2026-12-16) | Host `mlx_lm.server` + `compose.ayb-mlx.yaml`; `EVAL_AYB_MLX=1 ./scripts/eval-qa.sh evaluate …`; tokenizer `Metric-AI/Ayb-0.5-9B` | Same 76 Armenian held-out items, same retrieval (`lex=qdrant`, R@10 0.787), same judge. See comparison table below |

Tests: 108 unit and 37 integration/security tests pass, including new tests for weighted fusion, the trigram
switch, quick/deep scheduling and retention. End-to-end check over HTTP with the new model: Armenian answer
citing FSM law Article 6, in about 3.7 s.

Combined effect of A + B on the full set: accuracy **0.476 → 0.621**, fully correct **0.357 → 0.579**, wrong
answers **84 → 25**, faithful answers **0.44 → 0.85**, answer time p50 **5.75 s → 2.63 s**.

### E. Keyword search in Qdrant: design and measurements (2026-12-07)

PostgreSQL FTS ranked every chunk matching an OR of all question terms and prefixes (~71% of chunks), so
its cost grew linearly with the corpus. Now:

- **Sparse branch (Qdrant).** BM25-style sparse vectors built with `domain.text.words`. Stopwords are
  removed and terms hashed to stable uint32 ids (blake2b). Words of 5+ letters also get a prefix token
  `~` + first 5 letters, standing in for the FTS prefix terms. Documents store saturated term
  frequencies; Qdrant applies IDF at query time (`Modifier.IDF`). Query prefix tokens weigh 0.5.
- **Collection.** Dedicated sparse-only collection `chunks_lexical_<encoder fingerprint>`, independent of
  the embedding profile. It is filled from `chunks.lexical_text`, so it never needs re-embedding.
- **Exact-reference branch (PostgreSQL).** `ILIKE` on law numbers and quoted phrases of 3+ characters,
  which can use the trigram index. It is fused with the sparse branch by RRF, references weighted ×2 as
  before. FTS and trigram do not run.
- **Sync with ingestion.** Ingestion writes the sparse points and includes them in the publish-time count
  check. Cleanup, purge and deep reconciliation delete them. `api.cli rebuild-lexical` backfills the
  collection (2,657 chunks in 1.6 s).

Sweep `retrieval_sweep_lexical_qdrant.json` (482 items, keyword top 40, lexical weight 0.3):

| Variant | R@1 | R@5 | R@10 | R@20 | MRR | Keyword p50 / p95 |
|---|---|---|---|---|---|---|
| Hybrid, PostgreSQL FTS (previous) | 0.326 | 0.627 | 0.786 | 0.871 | 0.465 | 68 / 212 ms |
| **Hybrid, Qdrant sparse + references (new)** | **0.413** | **0.658** | **0.803** | **0.902** | **0.532** | **6 / 15 ms** |
| Hybrid, Qdrant sparse only | 0.438 | 0.693 | 0.795 | 0.911 | 0.551 | 3 / 5 ms |
| Keyword only: FTS / sparse + references | 0.081 / 0.259 | | 0.174 / 0.390 | | | |

By language (hybrid R@10): Armenian questions 0.801 → 0.797 (one item, noise), English 0.772 → 0.809.
Armenian keyword-only recall stays low with either engine (FTS 0.116, sparse + references 0.141). Dense
retrieval carries Armenian questions; an Armenian stemmer remains the open lever.

Encoder tuning (`sparse_tuning_round1/2.json`, hybrid R@10 all / Armenian):

| Setting | Result |
|---|---|
| `b` 0.75 → **0.5** | 0.788 → 0.803 / 0.797 → 0.797 |
| `b` 0.3 | 0.820 / 0.793. Higher overall, but the gain is all English, and it is the most-optimised of ~10 configurations on the same data |
| prefix 5+7, prefix 6, prefix weight 0.3 / 1.0, `k1` 0.9 / 1.5 | within ±0.006 of the chosen setting |
| reference weight 2 → 1, or no pure-number references | Armenian 0.797 → 0.776–0.780 (rejected) |

IDF is computed over the whole collection, all workspaces together ([security.md](security.md)).

### Generator comparison — Armenian held-out (76 items, same dataset split)

Same judge (`anthropic/claude-haiku-5.5`). Retrieval R@10 is ~0.79 wherever `lex` is listed (shared corpus).
Differences under ~5 points on 75 items are noise. Reports live under `evaluation/results/` (see
[INDEX.md](../evaluation/results/INDEX.md)).

#### Same day, Qdrant keyword index (2026-12-16)

| Generator | Accuracy | Fully correct | Answered | Faithful | hy language good | p50 | Notes |
|---|---|---|---|---|---|---|---|
| **Ayb-0.5-9B (MLX, local)** | **0.700** | **0.680** | **0.960** | 0.667 | 0.903 | 11.1 s | `cmp_hy_heldout_ayb-0.5-9b_mlx.json`; CC BY-NC; uses Ayb tokenizer |
| `qwen/qwen3.5-35b-a3b` (OpenRouter) | 0.627 | 0.560 | 0.760 | **0.807** | 0.930 | **3.1 s** | `cmp_hy_heldout_35b_qdrant_2026-12-16.json` |
| `qwen/qwen3.5-35b-a3b` (OpenRouter, 2026-12-07) | 0.673 | 0.627 | 0.747 | **0.893** | — | **2.7 s** | `lexical_qdrant_hy_heldout.json` (best hosted baseline) |

Ayb answers more often and scores higher on accuracy/strict accuracy on this set, but is **slower** on
Apple Silicon MLX (~11 s p50 vs ~3 s) and **less faithful** (0.67 vs 0.81–0.89): more answers that the
judge marks as going beyond the sources. Hosted 35b-a3b remains the default production generator for
speed, faithfulness and commercial licensing. Ayb is a strong local / Armenian-specialized option for
evaluation and offline use.

#### Earlier Qwen3.5-family OpenRouter sweep (postgres lexical era)

The prompt budget used `LLM_TOKENIZER_REPO=Qwen/Qwen3.5-9B` for these rows.

| Generator | Accuracy | Fully correct | Answered | Wrong | Faithful | Fluent Armenian | p50 | $/M in/out |
|---|---|---|---|---|---|---|---|---|
| `qwen/qwen3.5-9b` (previous) | 0.547 | 0.413 | 0.853 | 13 | 0.453 | 0.81 | 3.9 s | 0.085 / 0.125 |
| **`qwen/qwen3.5-35b-a3b` (chosen)** | 0.633 | 0.573 | 0.733 | 3 | 0.782 | **0.98** | **3.5 s** | 0.14 / 1.0 |
| `qwen/qwen3.5-27b` | 0.640 | 0.560 | 0.747 | 2 | 0.750 | 0.96 | 7.0 s | 0.26 / 2.6 |
| `qwen/qwen3.5-397b-a17b` | 0.647 | 0.613 | 0.707 | 2 | 0.811 | 0.96 | 6.7 s | 0.50 / 3.6 |

- 35b-a3b, 27b and 397b-a17b are within noise of each other (75 questions). 35b-a3b is about twice as fast
  and the cheapest, so it was chosen.
- `qwen3.5-122b-a10b` and `qwen3.5-plus` were excluded because they ignored the JSON schema in a probe.
  `qwen3.5-27b` once wrapped its answer in an array; it still scored well because the app repairs or abstains.
- The tokenizer check (`generator_tokens.provider_to_local_ratio_*` in reports) shows the provider's prompt
  count equals the local Qwen3.5 count, or exceeds it by exactly 180 tokens. That is a fixed overhead some
  providers add, not a tokenizer mismatch, and it fits inside `LLM_PROMPT_SAFETY_TOKENS=256`. Keep that
  margin at 256 or more.
- The stronger models abstain more (answered 0.73 against 0.85) instead of guessing: wrong answers fall
  from 13 to 3. Most remaining abstentions are the statistics reports (2.3).
- Some runs on the night of 2026-12-06 showed `inference_unavailable` errors. They were caused by the Mac
  sleeping (15-minute sleep cycles), not by OpenRouter. Every failed item was re-run with `--resume` under
  `caffeinate`, and all of them succeeded. Run long evaluations with `caffeinate -i -s ./scripts/eval-qa.sh ...`.

## 1. Measured baseline

Dataset `qa_fsm_laws_v1`: 488 AI-written test cases from all 149 published documents (2 passages per
document, each asked in Armenian and in English, plus 6 out-of-scope questions). Full evaluation:
26 min, $0.34 (generator $0.19, judge $0.15). Writing the dataset cost about $0.10. Reports:
`evaluation/results/qa_fsm_laws_v1_qwen35-9b.{json,md}`, `evaluation/results/cmp_hy_heldout_*.json`,
`evaluation/results/retrieval_sweep_qa_fsm_laws_v1.json`.

| Metric (482 answerable items) | Value |
|---|---|
| Accuracy (correct 1, partial 0.5) | **0.476** |
| Fully correct | 0.357 |
| Answered (not abstained) | 0.770 |
| Out-of-scope questions correctly refused | 6 / 6 |
| Faithful to cited excerpts (judge) | 0.437 |
| Cites the source document | 0.860 |
| Numbers from the passage present in answer | 0.708 |
| Answer in Armenian | 1.000 (judge: fluent 0.67, acceptable 0.32) |
| Latency per answer | p50 5.8 s, p95 10.0 s |
| Mean generator prompt | 4,001 tokens |

Failures by stage: 137 retrieval (evidence not in the hybrid top 10) and 173 generation (evidence
retrieved, answer wrong, partial or abstained).

By document type (accuracy, dense recall@10 → hybrid recall@10):

| Document type | Items | Accuracy | Dense R@10 | Hybrid R@10 |
|---|---|---|---|---|
| Laws (incl. EU directive, charter) | 72 | 0.62 | 0.96 | 0.90 |
| Case studies, claims, customary practice | 172 | 0.62 | 0.93 | 0.88 |
| Monthly / quarterly statistics | 216 | **0.30** | 0.57 | 0.48 |
| Other (presentations, reports) | 22 | 0.64 | 0.86 | 0.77 |

Retrieval, rank of the first chunk that contains the expected evidence:

| Variant | R@1 | R@5 | R@10 | R@20 | MRR |
|---|---|---|---|---|---|
| Dense only | **0.446** | **0.672** | **0.772** | **0.859** | **0.551** |
| Lexical only | 0.118 | 0.189 | 0.205 | 0.239 | 0.149 |
| Hybrid (what production uses) | 0.224 | 0.575 | 0.697 | 0.788 | 0.382 |

For Armenian questions lexical recall@10 is 0.116. The corpus is almost entirely English, so Armenian
words cannot match it.

### Retrieval sweep (481 items, no LLM calls, `./scripts/eval-qa.sh sweep`)

| Fusion variant | R@1 | R@5 | R@10 | R@20 | MRR | Lexical p50 |
|---|---|---|---|---|---|---|
| Hybrid, current (RRF 1:1, with trigram) | 0.264 | 0.534 | 0.692 | 0.802 | 0.394 | 2,449 ms |
| Dense only | **0.447** | **0.672** | 0.771 | 0.859 | **0.552** | – |
| Hybrid, lexical weight 0.3 | 0.328 | 0.626 | 0.784 | 0.871 | 0.467 | 2,449 ms |
| Hybrid, no trigram, lexical weight 0.3 | 0.326 | 0.626 | **0.786** | **0.871** | 0.466 | **85 ms** |
| Armenian items only: + English query (dense) | 0.419 | 0.718 | 0.817 | 0.871 | 0.550 | – |
| Armenian items only: dense only (reference) | 0.419 | 0.668 | 0.776 | 0.871 | 0.533 | – |

- At lexical weight 0.3, removing the trigram branch costs nothing in quality. At weight 1.0 it costs
  about 5 points of R@1. Lexical search drops from 2.4 s to 85 ms, about 40% of today's answer time.
- The sweep fuses the top 40 of each branch, as production does. The baseline table above used the top 20,
  hence the small differences in the "current" row.
- Weighting lexical at 0.3 recovers the recall that equal-weight fusion loses: R@10 rises from 0.692 to 0.786,
  slightly above dense alone. Dense alone still has the best top-1. Lexical is kept because exact
  references (article numbers, quoted phrases) are under-represented in this generated set.
- Adding an English version of an Armenian question improves R@5 by 5 points and R@10 by 4 points. That
  supports query translation (2.2), but it is a smaller lever than fusion and generator choice.
- One trigram query exceeded the 30 s PostgreSQL statement timeout during an earlier, more parallel sweep.
  Under concurrent chat load this would surface as a failed answer (`search_unavailable`).

### Generator comparison across model families (before the search fix)

Kept for reference. These ran with the old search. Non-Qwen models make the Qwen3.5 prompt budget approximate,
so section 0 compares Qwen3.5-family models instead.

| Generator (OpenRouter) | Accuracy | Fully correct | Answered | Wrong answers | Faithful | Fluent Armenian | Generator cost / 76 q |
|---|---|---|---|---|---|---|---|
| `qwen/qwen3.5-9b` (current) | 0.433 | 0.320 | 0.773 | 17 | 0.414 | 0.862 | $0.032 |
| `qwen/qwen3.6-flash` | 0.540 | 0.507 | 0.653 | 6 | 0.776 | 0.878 | $0.087 |
| `google/gemini-3.1-flash-lite` | 0.553 | 0.520 | 0.693 | 8 | **0.865** | **1.000** | $0.100 |
| `deepseek/deepseek-v4-flash` | **0.573** | **0.560** | 0.733 | 11 | 0.782 | **1.000** | **$0.030** |

All three alternatives beat the current model by 11–14 accuracy points and roughly double faithfulness.
They abstain more instead of guessing: 6–11 wrong answers against 17. `deepseek-v4-flash` is the best value,
with the highest accuracy at the same cost as today. `gemini-3.1-flash-lite` is the most faithful to its
citations. All three accept the app's request (JSON schema, `temperature`, `reasoning.enabled=false`,
`require_parameters`). `openai/gpt-6-luna` rejects `temperature` under `require_parameters`, and
`qwen/qwen3.5-flash` ignored the JSON schema in a probe, so both were excluded. 75 questions is a small sample;
differences under ~5 points are noise. Confirm on the full set before switching
(`--generator-model ...` without `--split/--language`, about 25 min).

## 2. Answer quality: recommendations

### 2.1 Fix rank fusion: hybrid halved the top hit (done, section 0)

Equal-weight RRF lets a weak lexical list push correct dense hits down: R@1 drops from 0.446 to 0.224.
Options, cheapest first:

1. Weight the lexical branch at 0.3 in `RankFuser` (new setting `RRF_LEXICAL_WEIGHT`) and turn the trigram
   branch off (see 3.1). Measured: R@10 0.692 → 0.786, MRR 0.394 → 0.466, lexical latency 2.4 s → 85 ms.
2. Use lexical mainly for what it is good at: exact references (article numbers, law numbers, quoted
   phrases). The `ref` branch already weighs double inside the lexical index.
3. Keep evaluating with `./scripts/eval-qa.sh sweep` before changing defaults. Also check the pilot law
   dataset (Armenian questions on an Armenian law), where lexical should help most
   (`evaluation/runner.py --dataset evaluation/datasets/pilot_law_ho63n_v1.jsonl`). Its earlier report
   already showed dense MRR 0.847 against hybrid 0.829.

### 2.2 Cross-language retrieval (Armenian questions, English documents), optional

Why it was proposed: most FSM documents are English, and Armenian words cannot match English text in the
keyword index (lexical R@10 0.12 for Armenian questions). Is it still needed after A + B? Probably not yet.
With lexical down-weighted, Armenian and English questions retrieve equally well (hybrid R@10 0.772 for both;
accuracy 0.633 Armenian against 0.610 English). The sweep estimates only +4 points R@10 from adding an
English query, at the cost of an extra LLM call per question. Revisit it if users mostly ask very short or
keyword-like Armenian questions, or if a corpus mixes many languages.

The documents are English, but users ask in Armenian. Translate the question to English once per request
and send both queries down the existing multi-query path. `HaystackRagEngine` already supports a second
query, used today for follow-up rewriting. With OpenRouter this costs about 0.5–1 s and a fraction of a cent.
Alternatively, detect the language of each chunk at index time and translate only when the selected KBs
contain mainly English text. The sweep's `dense+en` rows estimate the gain, using the dataset's English
twin of each Armenian question as the translation.

### 2.3 Statistics reports need structure, not better prompting (largest remaining gap)

Why it matters: after A + B, laws score 0.81, case studies 0.75 and statistics reports 0.45. The statistics
reports cause 104 of the 137 remaining false abstentions and 84 of the 101 retrieval failures, so no model
or prompt change can close the gap: the needed information is ambiguous or missing in the stored chunks.
It is needed only if users ask statistical questions ("how many claims against insurers in Q1 2025").
If they mainly ask about laws, rules and cases, this can wait. It requires re-processing those documents
(processing revision bump), so measure with the harness before and after.

Monthly and quarterly statistics are 45% of the test cases and scored 0.30 before A + B. Two causes are
visible in the data:

- Table serialization loses column headers. A row is stored as
  `Against banks, in connection with; Natural person: 34; Natural person: 4`, where both columns are
  labelled "Natural person". The original columns, property and non-property claims, are gone, so neither
  retrieval nor the model can tell what 34 and 4 mean. Fix multi-row header flattening in
  `adapters/extract_pdf._docling_table` and in chunking: repeat the full column path per cell, and keep the
  table caption with every row group.
- About 60 near-identical monthly templates differ only by month and year, and only the title says which.
  Parse the period from the title or first lines at ingest (`2024-08`, `2025-Q1`), store it as chunk
  metadata and a Qdrant payload field, and filter by it when the question names a period.
- For questions like "how many claims against banks in Q1 2025", a small structured table
  (`period, category, client type, metric, value`) filled at ingest and queried directly is far more
  reliable than RAG. The model also sums monthly numbers instead of using the quarterly total, as the
  judge's notes show.

### 2.4 Generator model

Done (section 0). `qwen/qwen3.5-9b` gave many partially correct answers and had low faithfulness (0.44). It
added claims that are not in the cited excerpts, such as invented "conflicts" between documents.
`qwen/qwen3.5-35b-a3b` keeps the Qwen3.5 tokenizer and chat template the app budgets with. On the full set
it raises faithfulness to 0.85 and cuts wrong answers by two thirds. If the Armenian model trained on the
Qwen3.5 architecture is later served behind an OpenAI-compatible endpoint (vLLM or Transformers), compare it
on the same dataset with `--generator-model`. The token-ratio check confirms the budget stays exact.

### 2.5 Near-duplicate documents

`Law on FSM.pdf` / `Law on FSM (1).pdf` / `FSM Law_07.08.24_eng.pdf`, and `1-st qrt 2025.pdf` /
`1-st qrt 2025 (2).pdf` are separate documents with different checksums. The model sometimes reports
"contradictions" between copies, and citations split across them. Detect near-duplicates at ingest
(MinHash over chunk shingles, at least 0.9 similarity) and ask the manager to keep one, or mark the older
one superseded.

### 2.6 Smaller items

- 6 OCR'd documents (174 pages, including `Annual Report 2024_Final.pdf`) have been waiting in
  `needs_review` since 2026-12-03 and are invisible to chat. Show the review queue more prominently,
  or allow "publish with warnings".
- Query rewriting for follow-up questions (`RAG_QUERY_REWRITE_ENABLED`) was disabled because of CPU cost.
  With OpenRouter it adds about 1 s, so enable and evaluate it.
- The reranker (`bge-reranker-v2-m3`) is implemented but off. On CPU it is slow; on OpenRouter-style
  hosting, or with a GPU, evaluate it on the same dataset.
- The test set is about 70% numeric questions. Add hand-written questions for procedures and definitions,
  and review the generated items that failed. Some reference answers may be wrong.

## 3. Performance: recommendations

Where the time goes for one answer (OpenRouter, unloaded): question embedding 0.2 s, Qdrant 0.003 s,
**lexical search 2.9 s (p50 on generated questions; p90 3.6 s)**, LLM 3–5 s. Lexical search is about half
of the answer time and lowers ranking quality on this corpus.

### 3.1 Trigram branch of lexical search: seconds per query, linear in corpus size (done: off by default)

`PostgresLexicalIndex` ORs up to 6 `word <% lexical_text` conditions. Common words ("claims", "against",
"natural") match more than half of all chunks, so PostgreSQL chooses a sequential scan and computes
`word_similarity` on every row:

```
Seq Scan on chunks c (actual time=38..1832 ms rows=1559)  -- 6 OR'ed <% conditions, 2,801 chunks
```

The FTS and reference branches take 2–60 ms. At 10× the corpus the trigram branch would take tens of
seconds, and under concurrent load Postgres sat at 100% CPU. Fix, in order of preference:

1. Run the trigram branch only as a fallback when FTS returns fewer than N hits (typos, inflections), or
   drop it. Measure with `./scripts/eval-qa.sh sweep` (`hybrid_no_trigram` row).
2. If fuzzy matching is needed, use the documented pg_trgm pattern: a `chunk_words(word)` table with a
   trigram index. Map each query word to similar vocabulary words (`similarity(word, :w) > 0.5`), then
   query FTS with those words. Cost is milliseconds and independent of chunk length.
3. Add an `english` tsvector for English chunks. Today everything uses `simple` with no stemming, so
   "claims" never matches "claim".

### 3.2 Parallelize retrieval branches

The Haystack pipeline runs `lexical` after `query_embedder → dense`, although they are independent.
Running them concurrently (Haystack `AsyncPipeline`, or a thread pool around the two branches) saves
min(embedding, lexical) per request: about 0.2 s once 3.1 is fixed.

### 3.3 Prompt size

The mean prompt is 4k tokens (8k for long law answers). Armenian is token-expensive for Qwen. With
OpenRouter this is cost and latency, not a hard limit. Lowering `EVIDENCE_TARGET_CHUNKS` from 6 to 5 after
the fusion fix improves top ranks, and enabling the reranker would trim the prompt without losing recall.

### 3.4 Ingestion speed

Median ingest job is 24 s, but the two chart-heavy annual reports took about 1.75 h each (~50 s/page).
`Law on Securities Market.pdf` (123 pages, no OCR) took 40 min.

- Docling runs TableFormer on every native page with default options. Set
  `table_structure_options.mode = TableFormerMode.FAST`, and set `accelerator_options.num_threads` to the
  worker's CPU limit (4).
- Skip table structure on pages whose pdfium probe finds no ruling lines or grid-like text.
- `docling_batch_pages = 16` re-opens and re-parses the PDF per batch. A larger batch is fine within the 6 GB
  limit for text PDFs.

### 3.5 Background work that grows forever

- Done (section 0): quick reconciliation every 5 minutes, deep once a day with retention.
- Reconciliation ran every 5 minutes and left one `jobs` row and one `outbox_events` row each time
  (407 reconcile jobs in 4 days). Nothing ever deletes old jobs, outbox events, expired sessions or audit
  rows. Add a retention step to reconciliation, for example: delete finished reconcile jobs and published
  outbox events older than 7 days, and expired sessions older than 30 days.
- Each reconcile scrolls every Qdrant point (`iter_version_ids`) and walks the whole blob tree. Trivial at
  2.8k chunks, expensive at 1M. Split it: lease recovery, requeue and stale runs every 5 min; orphan
  vector and blob sweeps hourly or nightly.

### 3.6 Small items

- Done (2026-12-07): `OpenAICompatibleChatModel.capabilities()` caches for 5 minutes like Ollama
  (`packages/adapters/llm.py`), so `/health/ready` no longer lists every OpenRouter model each poll.
- Every question makes a separate `/v1/tokenize` call (to reject over-long questions before a run is
  created) and later `/v1/embeddings`. The embedding endpoint already returns `token_counts` and rejects
  over-long input with 422, so the length check could move to the embedding call and save a round trip (~10 ms).
- Done (2026-12-07): OpenRouter `provider.data_collection: deny` in `compose.openrouter.yaml`; see
  `docs/security.md` (OpenRouter section) for egress and trust boundaries.

## 4. Engineering and operations

- The repository has no commits yet. Commit before making the changes above, so evaluation reports can
  record `code_version`.
- Run `./scripts/eval-qa.sh evaluate --split heldout --limit 100` after every change to prompts, chunking,
  retrieval settings or the model. Keep the `.json` reports to compare runs. About 100 items cost about $0.07.
- `evaluation/results/local/` is git-ignored. Copy reports you want to keep into `evaluation/results/`.

## 5. Do the workers need to run all the time?

Short answer: the **ingest worker** does not. The **dispatcher** and **maintenance worker** should keep
running, but they are tiny and could be merged into one process.

| Service | What needs it | Idle cost (measured) | Busy cost | Needed continuously? |
|---|---|---|---|---|
| `worker` (ingest: Docling, Tesseract, torch) | Only new uploads, re-OCR and re-index | 72 MB, ~0% CPU (Celery parent + 1 child blocked on Redis) | up to 6 GB / 4 CPU once Docling models load; the child keeps that memory until restart | **No.** 0 ingest jobs in the last 48 h |
| `dispatcher` | Moves outbox rows to Redis every 2 s; schedules reconciliation | 61 MB | same | Yes, while uploads are possible, or uploads stay "queued" |
| `worker-maintenance` | Cleanup after deletes/new versions, purge, reconciliation (lease recovery, stale chat runs) | 164 MB | small | Yes, but it could live inside the dispatcher process |
| `embedding` | **Every chat question** (query embedding) and ingestion | 840 MB | 2 CPU | Yes |

Why it is safe to stop the ingest worker: jobs are durable. The job row and outbox live in PostgreSQL,
and the Celery message waits in Redis, which is AOF-persisted. A stopped worker only means uploads stay
`queued` until it starts. Nothing is lost, and leases plus reconciliation already handle a worker that
disappears mid-job. While it is stopped, reconciliation re-publishes queued jobs every 15 minutes. That
adds duplicate messages, which the worker discards on claim, but the Redis list grows slowly.

Options, simplest first:

1. **Manual or scripted, Compose today.** Put `worker` under a Compose profile (`profiles: [ingest]`).
   `scripts/ingest-folder.sh` then runs `docker compose --profile ingest up -d worker`, then
   `bulk-ingest --wait`, then `docker compose stop worker`. Uploads through the UI need someone to start
   the worker, or option 2.
2. **One-shot drain command.** `python -m worker.drain` claims and runs every pending or queued ingest job
   with the existing `JobRunner` (no Celery involved) and exits when none are left. Trigger it from the
   ingest script, a systemd timer every few minutes, or cron. The cost is one container start (~10–20 s
   for Docling imports) per batch, not per document.
3. **Keep it running but give memory back.** Add `--max-tasks-per-child=20` or
   `--max-memory-per-child=3000000` (KiB) to the Celery command. The child that loaded Docling is replaced
   after N documents or above the limit, so idle memory falls back to ~70 MB instead of holding gigabytes.
   This is the smallest change and keeps UI uploads instant.
4. **Kubernetes later.** KEDA `ScaledObject` on the Redis list length `ingest`, with `minReplicaCount: 0`,
   gives true scale-to-zero. The same applies to the maintenance worker with a cron trigger.

Starting containers from inside the dispatcher would need the Docker socket mounted, which is
root-equivalent on the host. Avoid it.

**Implemented:** a variant of option 3 that avoids reloading models per document. The worker runs
`--autoscale=1,0`: the ingest process is forked when the first job arrives, handles the whole batch, and
exits about 30 s after the queue is empty. Option 1 is also in place: `STOP_WORKER_AFTER=1
./scripts/ingest-folder.sh`. Measured on a real 2-page PDF: worker memory rose to 1.48 GiB during ingestion
and fell to 271 MiB (container, including reclaimable cache; Celery parent RSS 68 MB) about 20 s after the
job. Before the change, that memory stayed allocated until restart, up to the 6 GB limit for large OCR
documents. Merge `worker-maintenance` into the dispatcher only if the container count matters.
