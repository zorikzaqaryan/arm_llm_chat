# Evaluation quality roadmap

Work plan for other agents. Audit date: **2027-01-02**. Corpus: `pdf_examples/FSM-docs` plus the live
stack (281 published documents, 10,535 chunks). Status values: `todo`, `doing`, `done`, `blocked`.
Fill results only from real checks. Do not treat a score as ground truth until the item that produced
it is `done`.

This file is the evaluation cleanup plan. Product scaling stays in [ROADMAP.md](../ROADMAP.md).
Harness usage stays in [docs/evaluation.md](../docs/evaluation.md). Measured product changes stay in
[docs/improvements.md](../docs/improvements.md) section 0.

## How to use this file

1. Read **Invariants**, then **Audit snapshot**, then pick the lowest-numbered `todo` whose
   dependencies are `done`.
2. Change one work item at a time. Keep a short note under that item: files touched, counts, leftover
   risk.
3. After dataset edits, run the cheap validators in **Verification**. After harness edits, run
   `.venv/bin/pytest -q tests/unit`.
4. Do not start a paid e2e run until P0 dataset gates pass.
5. Never `git commit` or `git push`. Never print document text, `.env` values, or secrets.

## Invariants

- Score only questions written in **Armenian letters**. Latin-letter Armenian, Russian, and English
  questions stay in the files as diagnostics. Keep them out of the headline score.
- Report **scenarios** and **lookup** separately. Never pool them. Report critical errors next to the
  score.
- `fresh_client.jsonl` and `fresh_lookup.jsonl` are held-out. Tune search and prompts on
  `tune_lookup.jsonl` and, if needed, `scenarios.jsonl`. Do not rewrite held-out items to fit a
  failing system.
- Evidence stays keyed by file SHA-256. Document ids change on re-import.
- Answers have **no legal sign-off**. A specialist review is a later gate, not a silent assumption.
- Live chat and scored tests use local `qwen3.6:27b`. Candidates must be open weight and light enough
  to self-host. Do not switch the generator back to Ayb. Do not add closed or too-heavy models.
- `kit_evaluate` calls `Container.rag` directly. HTTP, chat history, and the generation semaphore are
  out of the current score.
- `.rows.jsonl` files hold excerpts. Keep them under `evaluation/results/local/`.
- PostgreSQL is the source of truth. Unpublished documents are invisible to chat, so items that need
  them are corpus-blocked, not model failures.

## Audit snapshot (2026-12-31, refreshed 2027-01-02)

### Live corpus vs `pdf_examples`

| Fact | Value |
|---|---|
| Files under `pdf_examples/` | 294 in `FSM-docs/` after the ԱՊՊԱ law copy, plus the original stray PDF at `pdf_examples/` root |
| `FSM-docs` mix | 197 precedents, 84 banking files after the ԱՊՊԱ law, 13 business-practice; 28 DOCX |
| Imported documents | 287 current rows: 281 published + 6 same-text duplicates with no current version |
| Published / pending review / same-text duplicate | 281 / 0 unpublished current versions / 6 |
| Pending | None unpublished. 8/05 and 8/07 are published and still carry 8 review pages from the earlier OCR pass. |
| Active knowledge bases | `Բանկային գործունեություն` (78 published), `Գործարար Սովորույթներ` (13), `Նախադեպեր` (190) |
| Archived knowledge bases still named in old evals | `FSM-docs`, `Օրենքներ` |
| Stray root PDF | Original ԱՊՊԱ law download. A copy is published in `FSM-docs/.../Օրենքներ/`. The stored law is behind ARLIS 2026 amendments ՀՕ-104-Ն, ՀՕ-160-Ն, ՀՕ-378-Ն. |
| Ratings scan | `վարկանիշային կազմակերպություններ.pdf` (kit `D271`): 5 chunks after Docling table extraction. |

Checked again on 2027-01-02: 281 published documents, 10,535 chunks, quarantine empty, lookup quote
coverage 2800 / 2800. Duplicate aliases resolve to the published original (`D227-*`).

### Datasets now in `evaluation/datasets/`

| File | Rows | Role today | Quality |
|---|---:|---|---|
| `fsm_kit_v1/scenarios.jsonl` | 72 | Main client suite | 65 `hy`, 4 `hy-Latn`, 3 `ru`. 59 answer, 4 clarify, 9 abstain. S026/S027 validate against published 8/07. S035 rewritten to the printed amounts. |
| `fsm_kit_v1/lookup.jsonl` | 2,800 | Full extractive lookup | All `hy`. Quote coverage 2800 / 2800. D169-10 and D226-09 keys corrected to articles 1017 and 1168. |
| `fsm_kit_v1/lookup_sample.jsonl` | 120 | Search sample | 120 / 120 validate. Subset of `lookup`. |
| `fsm_kit_v1/tune_lookup.jsonl` | 500 | Search tuning | 40 `continuation` items, dropped from scored runs. 460 eligible. |
| `fsm_kit_v1/fresh_lookup.jsonl` | 120 | Held-out from `lookup_sample` and `tune_lookup` | Every row is also in `lookup.jsonl`. |
| `fsm_kit_v1/fresh_client.jsonl` | 69 | Held-out client | 61 `hy` + 8 `hy-Latn`. 4 clarify. F009 and F029–F033 keys were repaired earlier. |
| `fsm_kit_v1/lookup_500.jsonl` | 500 | Diagnostic subset | Subset of `lookup`. Overlaps `tune_lookup` by 102 ids. |
| `archive/qa_fsm_laws_v1.jsonl` | 488 | Archived | Old corpus. Not scored. |
| `archive/pilot_law_ho63n_v1.jsonl` | 21 | Archived | Old APPA pilot. Not scored. |

Original kit review queue `~/Documents/LLM_CHAT_DATA_EVAL/FSM-Eval-Kit/review.csv`: **2,872 / 2,872
`pending`**. No legal sign-off.

### Quote vs published chunks

Checked with `evaluation.kit.coverage` against live published `chunks.raw_text`. Threshold 0.5 is the
harness hit rule.

| Suite | Quote coverage &lt; 0.5 | Main cause |
|---|---:|---|
| scenarios | 0 | S026 and S027 now match published 8/07 |
| lookup | 3 | `D202-10`, `D217-07`, `D262-09` |
| lookup_sample | 2 | `D202-10`, `D262-09` |
| fresh_lookup | 0 | Quotes match after the P2 reindex |
| fresh_client | 0 | Quotes match; gold answers are paraphrases |

Checked again on 2027-01-01 after the P2 reindex. The table above is the current validator result.

Precedent title example: `D052-01` gold quote starts `Պահանջ-դիմում…`. The first extracted chunk of
`Նախադեպեր 2012 — Նախադեպ N 1.pdf` starts at the narrative and never contains `Պահանջ`. Retrieval
`evidence_rank` then fails even when the case body is found. 109 / 148 published `issue` quotes still
match after punctuation stripping; the other 39 do not.

Known bad keys already noted in `docs/improvements.md` and still present in `lookup.jsonl`:

- `D252-10`: unpublished 8/07, task `continuation`
- `D100-02`: expects a 2,000 dram mismatch. Extracted 2014 No. 9 text contains `213,300`, `182,500`,
  `28,800`. It does not contain `211,300` or `2,000`. Scenario **S051** uses the same fact pattern.
- `D057-01`: title quote coverage 0.36 against extracted chunks

`lookup_sample` skips `continuation` by design. `tune_lookup` still has 40. A local
`lookup_random_100.jsonl` still has 10.

### Harness and docs drift

- `docs/evaluation.md` and `.cursor/skills/armchat-eval/SKILL.md` still present the old
  `qa_generate` / `qa_evaluate` path, English questions, archived KB names, and Ayb/OpenRouter
  examples. Current generator is local `qwen3.6:27b`.
- `kit_evaluate` warns when a hash is missing. It still scores items whose gold document is pending.
  Docs say to drop those items before a scored run; the code does not.
- `kit_evaluate` has no `--language hy` filter. Headline tables still mix `hy-Latn` and `ru`.
  `kit_compare_e2e_scenarios.md` shows `hy-Latn` score **0.00** for every model.
- `kit_ablation.py` scores `scenarios` including Latin/Russian rows and unpublished S026/S027.
- `kit_fresh.py` insurance pattern `ապահովագր|ապպա` matches the bankruptcy law title
  (`…ԱՊԱՀՈՎԱԳՐԱԿԱՆ ԸՆԿԵՐՈՒԹՅՈՒՆՆԵՐԻ ՍՆԱՆԿՈՒԹՅԱՆ…`). F029–F033 are labeled `insurance` and cite that
  law. F031 asks when the Central Bank must file for bank insolvency.
- `evaluation/e2e_smoke.py` example still uses KB `Օրենքներ`.
- `scripts/eval-qa.sh` still documents `--kb FSM-docs`.
- Two schemas: `KitItem` (`fsm_kit_v1`) and `EvalItem` (pilot + generated).
- `evaluation/results/INDEX.md` lists 2026-12-30 OpenRouter kit runs. Later local runs live only
  under `evaluation/results/local/` (`after2-*`, `live-lookup_500`, unjudged
  `local-qwen36-27b-scenarios.json` with 65 Armenian rows and `answers.n = 0`).
- `qa_evaluate` / kit e2e skip HTTP and conversation history. Follow-up questions are unmeasured.

### What already works

- Kit conversion, SHA-256 evidence, retrieval / oracle / e2e modes, independent judge, paired
  comparison.
- Lookup covers the imported archive, including aliases.
- Held-out `fresh_*` files exist and do not overlap `lookup_sample`.
- Scenarios include clarify, abstain, multi-source, and source-conflict tasks.
- Duplicate detection keeps six same-text regulation copies out of the index.

## Target state

After this roadmap:

1. One current dataset family: `evaluation/datasets/fsm_kit_v1/`, with a manifest that names the
   scored files, language filter, and corpus fingerprint.
2. Headline scores use Armenian-letter questions whose gold documents are published and whose quotes
   are present in published chunks, or that are explicit abstentions.
3. Blocked items stay in a sidecar list with a reason. They are not silently deleted from history.
4. Lookup remains a search diagnostic. Client quality is scenarios + reviewed `fresh_client`.
5. Stale pilot/generated datasets and undocumented samples are archived or clearly marked unusable.
6. `docs/evaluation.md`, the eval skill, and `scripts/eval-qa.sh` describe the same commands.
7. A cheap validator fails CI-style local checks when a scored item points at unpublished text.

## Work items

Do P0 before any new headline number. P1 makes the sets trustworthy. P2 is cleanup and coverage.
P3 is later product evaluation.

### P0 — Stop scoring the wrong questions

| # | Item | Status | Depends |
|---|---|---|---|
| 0.1 | Add a dataset validator | done | — |
| 0.2 | Language-filter scored runs to Armenian letters | done | 0.1 |
| 0.3 | Quarantine unpublished-document items | done | 0.1 |
| 0.4 | Quarantine items whose quote is missing from published chunks | done | 0.1 |
| 0.5 | Freeze a scored manifest | done | 0.2–0.4 |

#### 0.1 Dataset validator

Add `evaluation/kit_validate.py` (or a `validate` subcommand) that, given a JSONL path and the live
DB:

- loads `KitItem` rows
- resolves `file_sha256` to published documents
- computes quote coverage against published chunks
- writes a machine-readable report: `ok`, `unpublished`, `quote_missing`, `language_out_of_scope`,
  `continuation`, `held_out`

Do not print quotes or answers. Print ids, reasons, and counts.

Acceptance: running it on `lookup_sample.jsonl` reports D249-05 as `unpublished` and D271-03 as
`quote_missing`. Unit-test the coverage and language rules with fixtures; do not call Docker from
unit tests. Integration coverage can stay a script.

Done 2026-12-31: `evaluation/kit_validate.py`, unit tests in `tests/unit/test_kit_validate.py`.
Live `lookup_sample`: 113 ok of 120. `unpublished`: D249-05. `quote_missing`: D103-01, D202-10,
D226-08, D262-09, D271-03, D277-09. Exit code 1 while any blocking reason remains.

#### 0.2 Armenian-letter headline filter

In `kit_evaluate.py` and `kit_ablation.py`:

- default scored language = `hy`
- add `--language hy|all` (`all` only for diagnostics)
- keep `answers_by.language` in the report
- skip `hy-Latn` and `ru` in the headline `summary.answers`

Update `docs/evaluation.md` in the same change. Memory already records this scope.

Acceptance: `scenarios.jsonl` e2e headline `n` is 65, not 72, unless `--language all`. Retrieval on
Latin rows may still run under `--language all`.

Done 2026-12-31: default `--language hy` in `kit_evaluate` and `kit_ablation`. Scenarios: 72 rows,
65 Armenian-letter, 63 after quarantine (S026 and S027 unpublished).

#### 0.3 Unpublished quarantine

Until 8/05 and 8/07 are published, scored runs must skip:

- scenarios: `S026`, `S027`
- lookup_sample: `D249-05`
- fresh_lookup: `D252-05`
- tune_lookup: `D249-01`, `D249-03`, `D249-06`, `D249-09`
- lookup: all `D249-*` and `D252-*` (20 ids)

Write `evaluation/datasets/fsm_kit_v1/quarantine.jsonl` with `{id, reason, until}`.
`until` is `publish:8_05`, `publish:8_07`, or `quote_in_index`.

Do not edit gold answers to match a decline. The questions are valid once the documents are
searchable.

Acceptance: validator + kit run skip those ids by default. `--include-quarantine` exists for
debugging and marks the report.

Done 2026-12-31: `evaluation/datasets/fsm_kit_v1/quarantine.jsonl` has 82 ids (22 unpublished,
60 quote missing). `kit_evaluate` and `kit_ablation` skip them unless `--include-quarantine`.

Updated 2027-01-01 after P2 reindex: quarantine now has 3 lookup ids (`D202-10`, `D217-07`,
`D262-09`). Unpublished 8/05 and 8/07 items and the ratings-scan ids were released.

Updated 2027-01-01 later the same day: those three quotes were table readings whose word order is
not in the extracted text. The items were rewritten to the indexed rows, lookup validation is
2800 / 2800, and `quarantine.jsonl` is empty.

#### 0.4 Missing-quote quarantine

Quarantine published items whose gold quote coverage is &lt; 0.5, starting with scored samples:

- lookup_sample: at least `D103-01`, `D202-10`, `D226-08`, `D262-09`, `D271-03`, `D277-09`
- fresh_lookup: at least `D066-01`, `D216-09`, `D271-10`, `D280-09`
- lookup: all `D271-02`…`D271-10` until the scan tables are re-extracted; all published `issue`
  items whose title line is absent from chunks

Keep the original rows. Record the extraction gap. Title repair belongs to P2 (corpus/extraction),
after which the validator can release the ids.

Acceptance: a scored lookup_sample run has zero `quote_missing` items. Report the skipped count.

Done 2026-12-31: the same sidecar covers lookup_sample quote gaps D103-01, D202-10, D226-08,
D262-09, D271-03, D277-09 and fresh_lookup D066-01, D216-09, D271-10, D280-09. Original dataset
rows are unchanged.

#### 0.5 Scored manifest

Add `evaluation/datasets/fsm_kit_v1/MANIFEST.json`:

```json
{
  "version": "fsm_kit_v1.1",
  "corpus": "pdf_examples/FSM-docs",
  "published_docs": 278,
  "chunks": 8611,
  "headline_language": "hy",
  "scored": {
    "scenarios": "scenarios.jsonl",
    "lookup_sample": "lookup_sample.jsonl",
    "fresh_client": "fresh_client.jsonl",
    "fresh_lookup": "fresh_lookup.jsonl"
  },
  "tuning": {"tune_lookup": "tune_lookup.jsonl"},
  "diagnostic": {"lookup": "lookup.jsonl"},
  "quarantine": "quarantine.jsonl"
}
```

Refresh counts from the live stack when the corpus changes. Kit commands should read the manifest
instead of hard-coding filenames in three docs.

Done 2026-12-31: `evaluation/datasets/fsm_kit_v1/MANIFEST.json` written with live counts
278 published documents and 8,611 chunks. Command defaults still name the files directly;
reading the manifest from the harness is left for 3.4.

### P1 — Data quality of the current kit

| # | Item | Status | Depends |
|---|---|---|---|
| 1.1 | Review and freeze the 72 scenarios | done | 0.5 |
| 1.2 | Repair or drop known bad lookup keys | done | 0.5 |
| 1.3 | Repair `fresh_client` gold errors | done | 0.5 |
| 1.4 | Stop treating extractive lookup as client quality | done | 0.5 |
| 1.5 | Fill `critical_error` on high-risk scenarios | done | 1.1 |

#### 1.1 Scenario review

Review every `hy` scenario against the published source, not against model answers.

Must-check ids:

- `S026`, `S027`: blocked on 8/07
- `S051`: same 213,300 vs 211,300 issue as `D100-02`. Confirm the extracted page 10 text. If the
  mismatch is not in the indexed text, rewrite the expected answer to the printed figures only, or
  quarantine until extraction is fixed.
- `S007`, `S018`, `S025`, `S048`: clarify items. Confirm the missing fact is truly missing.
- `S058`–`S065`: abstentions. Keep.
- `S066`–`S072`: language variants. Keep in file, exclude from headline.
- Multi-source: `S008`, `S013`, `S018`, `S030`, `S033`, `S036`, `S037`, `S041`, `S043`, `S044`,
  `S047`, `S048`, `S049`, `S054`. Confirm every evidence quote is in published chunks.

Record `review_status` in a sidecar `scenarios.review.jsonl`: `accepted`, `rewritten`,
`quarantined`. Do not invent legal advice. If a key is ambiguous, quarantine it.

Acceptance: every headline scenario id is `accepted` or `rewritten`. Diff of rewritten rows is
listed in the sidecar.

Done 2026-12-31: `scenarios.review.jsonl` has 72 rows. 63 headline ids are `accepted`. S026 and
S027 stay `quarantined` (8/07). S051 is accepted: the published last chunk prints 213,300 and the
components 182,500 and 28,800. No scenario gold row was rewritten.

#### 1.2 Known bad lookup keys

| Id | Action |
|---|---|
| `D100-02` | Same check as S051. Rewrite to the printed total, or quarantine. |
| `D057-01` | Quarantine until the precedent title line is in chunks, or retarget the question to text that is in the first chunk. |
| `D252-10` | Already unpublished + continuation. Keep quarantined. |
| `D271-02`…`D271-10` | Quarantine until OCR/table extraction contains the rating cells. The original kit stored a partial transcription in `scan_transcription.jsonl`; use it only as a diagnostic, not as indexed gold, unless those strings are added to the document through the normal ingest path. |
| `D009-06` | Encoding artifact `ü` in the expected answer. Normalize to the character that is actually in the chunk. |
| `D249-02` | Latin `O` in `Oֆերտային`. Same: match indexed text. |

Then sample-review at least 10 items per lookup topic (`precedent`, `regulation`, `law`,
`business_practice`) and every `authored` lookup (`reference_type=authored`, 83 rows). Log decisions
in `lookup.review.jsonl`.

Done 2026-12-31: D100-02 accepted (printed figures are indexed). D057-01, D252-10, D249-02 and
D271-02…D271-10 except D271-04 stay quarantined. D009-06 kept: `ü` is in the published chunk.
D260-08 quarantined: the signature name is absent from chunks. Reviewed all 83 authored rows and
10 items per topic; decisions are in `lookup.review.jsonl`.

#### 1.3 `fresh_client` gold repair

Held-out does **not** mean frozen-wrong. Fix keys that contradict the source. Do not change a
question because the chat missed it.

Required fixes:

- `F009` / `F009L`: `կրեդիտառու` is the borrower. The gold sentence must name the creditor/bank
  correctly, matching the mortgage-law quote.
- `F029`–`F033` and `F031L`: relabel topic from `insurance` to the bankruptcy/licensing law, or
  replace them with real insurance questions. The insurance regex must not match
  `ԱՊԱՀՈՎԱԳՐԱԿԱՆ ԸՆԿԵՐՈՒԹՅՈՒՆՆԵՐԻ ՍՆԱՆԿՈՒԹՅԱՆ`.
- `F023`: the gold answer states a general liability rule from one 2015 precedent. Rewrite so the
  answer is about **that case**, or quarantine. A single mediator decision is not a rule for a new
  trolleybus accident.
- Clarify quota: generator targeted 6 clarify items and wrote 2 (`F015`, `F016`). Add reviewed
  Armenian clarify items until the held-out client set has at least 4, without copying scenario
  wording.
- Latin variants: keep as diagnostics only.

Also fix `kit_fresh.py` so a regenerated set cannot repeat these bugs:

- insurance pattern requires an insurance document, not any title containing `ապահովագր`
- reject gold answers whose legal role terms contradict the quote
- fail the run if clarify count is below the requested number
- write Latin variants to a sidecar, or mark them `language=hy-Latn` and exclude from headline

Acceptance: validator quote coverage ≥ 0.95 for every answerable `fresh_client` item (already true
on 2026-12-31). Manual review of all 39 Armenian rows recorded in `fresh_client.review.jsonl`.

Done 2026-12-31: F009 and F009L require the borrower's consent. F029–F033 and F031L are
`bank_insolvency`. F023 is limited to the 2015 No. 12 case. All 41 Armenian rows are in
`fresh_client.review.jsonl`. Added clarify items F011 and F022 (quota now 4). `kit_fresh.py`
requires an insurance title, rejects borrower/creditor role swaps, and fails when the clarify
count is below the requested number. Latin rows stay `hy-Latn`.

Leftover risk: only two published titles match the insurance filter (Ապպա-1, Ապպա-2), and three
unused passages remain. A full regeneration of six insurance answers would not have enough unused
passages. Precedent files are titled only by year and number.

#### 1.4 Lookup is a search diagnostic

Lookup questions usually name the act and paste a cue from the gold quote (1,614 / 2,800). That is
useful for retrieval. It is a weak measure of client chat.

Rules for later reports:

- retrieval / ablation / fusion: `lookup`, `tune_lookup`, `fresh_lookup`
- answer quality: `scenarios` + `fresh_client` (Armenian letters)
- paid lookup e2e: optional, labeled **extractive lookup**, never averaged with scenarios
- drop `continuation` from every scored or tuned lookup sample (`SAMPLE_SKIP_TASKS` already does
  this for `lookup_sample` and `fresh_lookup`; apply it to `tune_lookup` and any random 100)

`lookup_500.jsonl` is undocumented. Either add it to the manifest with a stated sampling rule, or
move it to `evaluation/results/local/` and stop treating it as a dataset.

Done 2026-12-31: docs, skill, and `eval-qa.sh` label lookup as a search diagnostic. `kit_evaluate`
and `kit_ablation` drop `continuation` on lookup suites. `lookup_500.jsonl` is listed in the
manifest as diagnostic; it overlaps `tune_lookup` by 102 ids.

#### 1.5 Critical-error field

39 / 72 scenarios and 2,800 / 2,800 lookups have an empty `critical_error`. The judge still flags
wrong amounts, parties, and outcomes, but empty keys make review slower.

Fill `critical_error` for every headline scenario whose task is amount, deadline, calculation,
source_conflict, remedy, or abstain. Leave lookup empty unless a wrong number would be dangerous;
if filled, keep it short.

Done 2026-12-31: filled the eight empty high-risk headline scenarios (S006, S014, S016, S022,
S032, S039, S045, S056). Abstentions already had the field.

### P2 — Corpus, extraction, and eval coverage

| # | Item | Status | Depends |
|---|---|---|---|
| 2.1 | Publish or explicitly defer 8/05 and 8/07 | done | — |
| 2.2 | Re-extract the ratings scan `D271` | done | — |
| 2.3 | Restore precedent title lines into indexed text | done | — |
| 2.4 | Decide the stray APPA-law PDF | done | — |
| 2.5 | Coverage gaps in client scenarios | done | 1.1, 1.3 |

These items change the corpus or extraction. Follow `armchat-ingest` / `armchat-reimport`. After any
re-extract, re-run the P0 validator before scoring.

#### 2.1 Pending regulations

8/07 blocks two headline scenarios. 8/05 blocks lookup samples. Either complete OCR review and
publish, or keep the quarantine and say so in every report. Do not score a decline as a model error
while the document is unpublished.

Done 2026-12-31: both regulations were reviewed and published. 8/07 page 18 is an empty grid with
no text. 8/05 review pages are complaint-form scans with usable Armenian OCR. After the extractor
change they were reindexed and acknowledged again. S026 and S027 now validate.

#### 2.2 Ratings scan

`D271` is published with 3 short chunks. Table questions cannot succeed. Re-OCR or replace the file,
re-ingest, then release quarantined `D271-*` only if quote coverage ≥ 0.5.

Done 2026-12-31: scanned pages now also run Docling table extraction. `D271` has 5 chunks and the
rating cells are in the index. Gold quotes for `D271-02`…`D271-10` were retargeted to the indexed
table wording. Coverage is ≥ 0.96. Those ids left quarantine.

#### 2.3 Precedent titles

Many `issue` gold quotes are the cover line `Պահանջ-դիմում…`. Extraction dropped that line on a
large share of precedents (39 / 148 published `issue` quotes fail a punctuation-stripped substring
check; more fail shingle coverage). Options, in order:

1. Fix extraction/chunking so the cover line is indexed.
2. If the line is truly absent from the PDF text layer, retarget `issue` questions to the first
   sentence that **is** indexed, and record the rewrite.

Do not lower `CHUNK_COVERAGE` to hide missing titles.

Done 2026-12-31: headings stay in chunk `raw_text`, and a first-page running header is kept when it
carries a title. After reindexing all 190 published precedents, every page-1 cover line that
extraction already had (`Պահանջ-դիմում`) is also in the chunks: 144 / 144. The other 46 still lack
that line on the extracted first page.

Checked 2027-01-01: the 46 are not dropped titles. 28 are DOCX precedents whose source files never
contain `Պահանջ-դիմում`; the opening subject line is in the chunks. Three PDF precedents also lack
that phrase in the source text. Every lookup `issue` quote now has coverage of at least 0.5.

#### 2.4 Stray APPA law PDF

`pdf_examples/` root holds the APPA law used by `pilot_law_ho63n_v1.jsonl`. It is not in `FSM-docs`
and not indexed. Pick one:

- move it into `FSM-docs/Բանկային գործունեություն/Օրենքներ/` and ingest, then retire or rewrite the
  pilot set against the new hash; or
- leave it out of the corpus and mark the pilot dataset `unusable: document not in corpus`.

Do not leave a 21-item hand-written set pointing at an archived KB.

Done 2026-12-31: the APPA law was copied into `FSM-docs/Բանկային գործունեություն/Օրենքներ/` and
published (37 pages, 172 chunks). The stray root file stays as the original download. The pilot
set is still a P3 archive item.

#### 2.5 Client-scenario coverage

Current headline scenarios under-cover ordinary archive use:

- 197 precedent files, 8 authored `bank_cases` scenarios
- 13 business-practice files, 6 scenarios
- banking regulations: lookup-heavy, few client questions
- no conversation / follow-up items
- `fresh_client` insurance slice is contaminated (P1.3)

After P1, add a small reviewed Armenian client set (target: +20 to +30) from published documents
that scenarios never cite. Prefer everyday wording (`վարկ`, `տոկոս`) and require the year+number
for precedents. Keep new items held-out if search was tuned on `scenarios.jsonl`.

Done 2026-12-31: added 20 reviewed Armenian `fresh_client` items (`F034`–`F053`) from documents
scenarios never cite: 8/05, 8/06, 8/07, the ratings decision, the APPA law, 2023–2024 precedents,
and bank business-practice notes. Quote coverage is ≥ 0.83. Held-out Armenian count is 61.

### P3 — Structure, docs, harness cleanup

| # | Item | Status | Depends |
|---|---|---|---|
| 3.1 | Archive stale datasets | done | 2.4 |
| 3.2 | Align docs, skill, and `eval-qa.sh` | done | 0.2, 0.5 |
| 3.3 | Results index includes current local generator | done | — |
| 3.4 | Split diagnostic vs scored commands | done | 0.5 |
| 3.5 | Optional: HTTP and multi-turn eval | todo | 1.1 |

#### 3.1 Archive stale datasets

Done 2027-01-02: `pilot_law_ho63n_v1.jsonl` and `generated/qa_fsm_laws_v1.jsonl` are in
`evaluation/datasets/archive/`. `lookup_500.jsonl` stays as a diagnostic subset of `lookup`.

Keep `runner.py`, `qa_generate.py`, `qa_evaluate.py`, `retrieval_sweep.py`, `sparse_tuning.py` until
the kit validator and retrieval modes fully replace them. Document them as **legacy**. Do not
generate a new English QA set: English questions are out of headline scope.

`schema.EvalItem.language` is still `hy|en`. Leave it for the legacy tools.

#### 3.2 Docs and skill

Update in one pass:

- [docs/evaluation.md](../docs/evaluation.md): FSM kit first; Armenian-letter headline; local
  `qwen3.6:27b`; `fresh_*` held-out; quarantine; no Ayb as current generator
- `.cursor/skills/armchat-eval/SKILL.md` and `.claude/skills/armchat-eval/SKILL.md`
- `scripts/eval-qa.sh` header comments (`FSM-docs` KB, OpenRouter-only wording)
- `evaluation/e2e_smoke.py` example KB → an active KB
- [AGENTS.md](../AGENTS.md) evaluation blurb if commands changed
- this roadmap: mark items `done`

Done 2027-01-02: `docs/evaluation.md`, both eval skills, `eval-qa.sh`, and the smoke-test example
name the FSM kit, local `qwen3.6:27b`, Armenian headline scoring, and manifest preflight.
A random 200 lookup e2e on prompt v3 scored 0.927 with 2 critical errors. List-item page pins
are deployed. Prompt v5 is not live: it introduced a critical error on `D277-02`.

#### 3.3 Results index

`scripts/agent/results_index.py` only indexes `evaluation/results/*.json`. After a local
`qwen3.6:27b` run worth keeping:

1. copy the `.json` (never `.rows.jsonl`) into `evaluation/results/`
2. regenerate `INDEX.md`
3. label generator `qwen3.6:27b` and dataset filename

Do not copy unjudged reports (`answers.n = 0`) into the index.

INDEX still ranks `qwen4-max` first. Keep those rows as history. New comparisons use self-hostable
models only.

#### 3.4 Command split

Target default commands (after P0):

```bash
D=evaluation/datasets/fsm_kit_v1
R=evaluation/results/local
# validate before scoring
./scripts/eval-qa.sh kit-validate --dataset $D/lookup_sample.jsonl --out $R/validate_lookup_sample.json
# search
./scripts/eval-qa.sh kit --mode retrieval --language hy --dataset $D/tune_lookup.jsonl --out $R/retrieval_tune.json
# client answers, local generator
EVAL_LOCAL_GENERATOR=1 ./scripts/eval-qa.sh kit --mode e2e --language hy \
  --dataset $D/scenarios.jsonl --concurrency 1 --out $R/e2e_scenarios_hy.json
```

Wire `kit-validate` into `scripts/eval-qa.sh`. Local Ollama stays concurrency 1 unless a later
measurement shows otherwise.

#### 3.5 Later product eval (not required for kit cleanup)

- HTTP path (`e2e_smoke` / chat API) on a handful of Armenian scenarios
- one follow-up question per conversation
- judge calibration: 30 human labels vs `claude-haiku-5.5` before treating 2–3 point gaps as real
- specialist legal review of accepted scenarios

Do not start 3.5 until P0 and P1.1–P1.3 are `done`.

## Verification

Cheap, no paid judge:

```bash
./scripts/agent/status.sh
./scripts/agent/dbq.sh review
PYTHONPATH=. .venv/bin/python -m evaluation.kit_validate --dataset evaluation/datasets/fsm_kit_v1/scenarios.jsonl
PYTHONPATH=. .venv/bin/python -m evaluation.kit_validate --dataset evaluation/datasets/fsm_kit_v1/lookup_sample.jsonl
.venv/bin/pytest -q tests/unit
```

Until `kit_validate` exists, the P0.1 implementer writes it first.

Retrieval-only after dataset quarantine:

```bash
EVAL_LOCAL_GENERATOR=1 ./scripts/eval-qa.sh kit --mode retrieval --language hy \
  --dataset evaluation/datasets/fsm_kit_v1/lookup_sample.jsonl \
  --out evaluation/results/local/retrieval_lookup_sample_hy.json
```

A scored e2e run is allowed only when:

- validator reports 0 unpublished and 0 quote_missing in the scored slice
- `--language hy`
- judge is on
- report lists skipped quarantine ids
- scenarios and lookup are separate

Noise: differences under ~5 points on ~65 scenario items are not a product change. Use
`evaluation.kit_compare` and p &lt; 0.05.

## Suggested order for the next agent

P0–P2 kit cleanup is done. Remaining evaluation work:

1. Remeasure official headline e2e on live `qwen3.6:27b` / prompt v3: `scenarios` (now 66 Armenian
   items including `S073`) and held-out `fresh_client`. The 2027-01-01 scores 0.869 / 0.672 predate
   later search fixes.
2. Diagnose remaining `fresh_client` misses. On the 2027-01-01 run: 16 retrieval failures, 14
   generation failures, 9 critical (`F002`, `F007`, `F016`, `F019`, `F020`, `F034`, `F036`, `F046`,
   `F049`). Weak topics: deposits 0.417, mortgage 0.500, records 0.500, credit 0.571.
3. Keep lookup as a search diagnostic. Do not pool it with client scores.
4. 3.5 HTTP and multi-turn eval, then judge calibration and specialist legal review.
5. After any corpus or extraction change, rerun `kit-validate` and refresh `MANIFEST.json`.

Do not regenerate the whole kit from `FSM-Eval-Kit` unless hashes changed. Do not tune on `fresh_*`.

## Out of scope

- Changing the live generator or prompt as part of eval cleanup
- Indexing eval questions or gold answers
- Pooling suites
- Scoring Latin, Russian, or English questions
- Closed or non-self-hostable models
- Treating unreviewed AI keys as legally approved
- Reading report `.json` files whole; use `evaluation/results/INDEX.md` and
  `jq '.summary.answers'` / `jq '.summary.overall'`
