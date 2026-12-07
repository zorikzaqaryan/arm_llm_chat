# Q&A accuracy report

- Dataset: `qa_fsm_laws_v1.jsonl` (488 items: 482 answerable, 6 out-of-scope)
- Generator: `qwen/qwen3.5-35b-a3b`; judge: `anthropic/claude-haiku-5.5`; time: 2026-12-07T01:07:50+00:00
- Estimated cost (USD): 0.393

## Headline

| Metric | Value |
|---|---|
| accuracy | 0.621 |
| strict_accuracy | 0.579 |
| answered_rate | 0.716 |
| false_abstention_rate | 0.284 |
| correct_abstention_rate | 1.000 |
| faithful_rate | 0.852 |
| cites_source_document_rate | 0.948 |
| cites_evidence_rate | 0.919 |
| numeric_facts_rate | 0.864 |
| armenian_answer_rate | 0.841 |
| judge_language_good_rate | 0.864 |
| repair_rate | 0.003 |
| infrastructure_errors | 0 |

`accuracy` counts correct = 1, partially correct = 0.5, wrong or abstained = 0 over answerable items.

## Outcomes and failure stage

| Outcome | Count |
|---|---|
| correct | 279 |
| correct_abstention | 6 |
| false_abstention | 137 |
| incorrect | 25 |
| partially_correct | 41 |

Failure stage: `retrieval` = the evidence chunk was not in the hybrid top 10; `generation` = it was retrieved but the answer was wrong or abstained.

| Stage | Count |
|---|---|
| generation | 102 |
| retrieval | 101 |

## Retrieval (rank of the first chunk containing the expected evidence)

| Variant | target | R@1 | R@5 | R@10 | R@20 | MRR |
|---|---|---|---|---|---|---|
| dense | evidence | 0.446 | 0.672 | 0.772 | 0.859 | 0.551 |
| dense | document | 0.585 | 0.770 | 0.855 | 0.919 | 0.670 |
| lexical | evidence | 0.083 | 0.145 | 0.166 | 0.239 | 0.113 |
| lexical | document | 0.143 | 0.274 | 0.378 | 0.541 | 0.213 |
| hybrid | evidence | 0.334 | 0.639 | 0.772 | 0.859 | 0.468 |
| hybrid | document | 0.500 | 0.761 | 0.859 | 0.919 | 0.614 |

Latency per answer (s): p50 2.630, p95 5.520, max 15.060. Mean generator prompt: 3730 tokens.

## Breakdown

| language | n | accuracy | strict_accuracy | answered_rate | faithful_rate | hybrid_evidence_recall@10 |
|---|---|---|---|---|---|---|
| en | 241 | 0.610 | 0.568 | 0.710 | 0.889 | 0.772 |
| hy | 247 | 0.633 | 0.589 | 0.722 | 0.816 | 0.772 |

| category | n | accuracy | strict_accuracy | answered_rate | faithful_rate | hybrid_evidence_recall@10 |
|---|---|---|---|---|---|---|
| abstention | 6 | – | – | – | – | – |
| date | 22 | 0.659 | 0.591 | 0.727 | 0.812 | 0.909 |
| definition | 12 | 0.875 | 0.833 | 0.917 | 0.818 | 0.917 |
| entity | 10 | 0.650 | 0.600 | 1.000 | 0.900 | 0.600 |
| fact | 50 | 0.700 | 0.580 | 0.860 | 0.744 | 0.960 |
| number | 338 | 0.565 | 0.541 | 0.642 | 0.899 | 0.716 |
| procedure | 50 | 0.840 | 0.760 | 0.960 | 0.750 | 0.900 |

| knowledge base | n | accuracy | strict_accuracy | answered_rate | faithful_rate | hybrid_evidence_recall@10 |
|---|---|---|---|---|---|---|
| FSM-docs | 478 | 0.618 | 0.575 | 0.713 | 0.853 | 0.770 |
| FSM-docs, Օրենքներ | 6 | – | – | – | – | – |
| Օրենքներ | 4 | 1.000 | 1.000 | 1.000 | 0.750 | 1.000 |

## Weakest documents (lowest accuracy first)

| document | n | accuracy | strict_accuracy | answered_rate | faithful_rate | hybrid_evidence_recall@10 |
|---|---|---|---|---|---|---|
| 1-st qrt 2024.pdf | 2 | 0.000 | 0.000 | 0.000 | – | 0.500 |
| 2-cv 2025 (2).pdf | 2 | 0.000 | 0.000 | 0.500 | 0.000 | 1.000 |
| 3-rd qrt 2024.pdf | 2 | 0.000 | 0.000 | 0.000 | – | 1.000 |
| April 2023.pdf | 2 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| April 2024.pdf | 2 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| April 2025.pdf | 2 | 0.000 | 0.000 | 0.500 | 0.000 | 0.000 |
| April 2026.pdf | 2 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| August 2024.pdf | 2 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| August 2025.pdf | 2 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| August 2026.pdf | 2 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| December 2022.pdf | 2 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| December 2024.pdf | 2 | 0.000 | 0.000 | 0.500 | 0.000 | 0.500 |
| December 2025.pdf | 2 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| February 2024.pdf | 2 | 0.000 | 0.000 | 0.500 | 0.000 | 0.000 |
| February 2025.pdf | 2 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| January 2025 (1).pdf | 2 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| January 2025.pdf | 2 | 0.000 | 0.000 | 0.500 | 1.000 | 0.000 |
| January_2024.pdf | 2 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| July 2023.pdf | 2 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| July 2025.pdf | 2 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| July 2026.pdf | 2 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| June 2022.pdf | 4 | 0.000 | 0.000 | 0.000 | – | 0.750 |
| June 2023.pdf | 2 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| June 2025.pdf | 2 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| MARCH 2023.pdf | 4 | 0.000 | 0.000 | 0.250 | 0.000 | 0.500 |

## Failed or partial items (203; first 40)

### 1-1-ab11ca-c5-en — false_abstention (generation)

- Document: 1 (1).pdf; evidence rank (hybrid): 7; source document rank: 2
- Question: How many times of entering a wrong PIN code can cause an ATM to seize a payment card?
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### 1-st-qrt-2024-733f18-c2-hy — false_abstention (retrieval)

- Document: 1-st qrt 2024.pdf; evidence rank (hybrid): 11; source document rank: 1
- Question: 2024 թվականի առաջին եռամսյակում ֆիզիկական անձանցից քանի՞ պահանջ է ստացվել փողի փոխանցման կազմակերպությունների դեմ։
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### 1-st-qrt-2024-733f18-c2-en — false_abstention (generation)

- Document: 1-st qrt 2024.pdf; evidence rank (hybrid): 8; source document rank: 1
- Question: How many claims from natural persons were received against money transfer organisations in the first quarter of 2024?
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### 1-st-qrt-2025-2-73820b-c2-hy — false_abstention (generation)

- Document: 1-st qrt 2025 (2).pdf; evidence rank (hybrid): 3; source document rank: 3
- Question: 2025 թվականի առաջին եռամսյակում Օմբուդսմենի գրասենյակ ֆիզիկական անձանց որքան հայց է ստացել ապահովագրական կազմակերպությունների դեմ՝ CMTPLI (ներառյալ Բյուրո) ապահովագրության վերաբերյալ:
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### 1-st-qrt-2025-2-73820b-c2-en — incorrect (generation)

- Document: 1-st qrt 2025 (2).pdf; evidence rank (hybrid): 3; source document rank: 3
- Question: In Q1 2025, how many claims from natural persons against insurance organisations concerned CMTPLI (including Bureau) at the Financial System Mediator's Office?
- Answer: 2025 թվականի առաջին եռամսյակում (Q1) Ֆինանսական համակարգի միջնորդի գրասենյակում բնական անձանց կողմից ապահովագրական կազմակերպությունների դեմ ներկայացված CMTPLI (ներառյալ Բյուրո) վերաբերյալ հայտերի քանակը կազմել է 1443։
- Judge: The system cited a different version of the Q1 2025 statistics and reported 1443 instead of the 1618 shown in the source passage; the wrong number makes the answer incorrect even though it is well-sourced to its excerpt and fluent Armenian. Missing/wrong: The answer gives 1443, which is the CMTPLI figure from a different document (1-st qrt 2025.pdf). The source passage for 1-st qrt 2025 (2).pdf gives 1618 natural-person claims for CMTPLI (including Bureau) against insurance organisations, which is the correct figure.

### 1-st-qrt-2025-2-73820b-c3-hy — false_abstention (retrieval)

- Document: 1-st qrt 2025 (2).pdf; evidence rank (hybrid): 20; source document rank: 11
- Question: Ֆինանսական համակարգի միջնորդը 2025 թվականի հունվար-մարտ ամիսներին քանի հայտարարագիր է քննարկել և կարգավորել, և որքան գումար է փոխհատուցվել հաճախորդներին:
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### 1-st-qrt-2025-9c7154-c2-hy — false_abstention (retrieval)

- Document: 1-st qrt 2025.pdf; evidence rank (hybrid): 18; source document rank: 2
- Question: 2025 թվականի 1-ին եռամսյակում ֆիզիկական անձինք քանի՞ հայց են ներկայացրել ապահովագրական կազմակերպությունների դեմ՝ առողջության ապահովագրության հետ կապված՞
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### 1st-quarter-fd51d7-c4-hy — false_abstention (generation)

- Document: 1st quarter.pdf; evidence rank (hybrid): 6; source document rank: 6
- Question: Ֆինանսական համակարգի միջնորդի կողմից 2022 թվականի հունվար-մարտ ամիսներին քննված և կարգավորված հայտարարությունների ընդհանուր քանակը որքա՞ն է և հաճախորդներին ինչ գումար է փոխհատուցվել։
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### 1st-quarter-fd51d7-c4-en — false_abstention (retrieval)

- Document: 1st quarter.pdf; evidence rank (hybrid): 19; source document rank: 19
- Question: How many claim statements did the Financial System Mediator review and settle from January to March 2022, and how much money was compensated to customers?
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### 2-cv-2025-2-99b9bc-c1-hy — incorrect (generation)

- Document: 2-cv 2025 (2).pdf; evidence rank (hybrid): 1; source document rank: 1
- Question: Ապրիլ–հունիս 2026 թվականի հաշվետու ժամանակաշրջանում ֆիզիկական անձանց քանի՞ դիմում է ներկայացվել ապահովագրական կազմակերպությունների դեմ՝ ՔՄՏՊԼԻ (այդ թվում՝ Բյուրո) հետ կապված:
- Answer: 2026 թվականի ապրիլ ամսին ֆիզիկական անձանց կողմից ապահովագրական կազմակերպությունների դեմ ներկայացված քՄՏՊԼԻ (այդ թվում՝ Բյուրո) հետ կապված դիմումների քանակը կազմել է 398։ 2026 թվականի մայիս ամսին նույն կատեգորիայի դիմումների քանակը տվյալներում չի նշված, սակայն ապահովագրական կազմակերպությունների դեմ ընդհանուր դիմումները կազմել են 410, որոնց մեջ CMTPLI-ի դեպքում նշված է 381 դիմում (սա համապատասխանում է 2025 թվականի տվյալներին, ուստի 2026 թ. մայիսի համար կոնկրետ տվյալ չկա)։ 2026 թվականի հունիս ամսվա համար առանձին տվյալներ ապահովագրական կազմակերպությունների դեմ CMTPLI-ի հետ կապված դիմումների մասին 
- Judge: The question asks for the April–June 2026 total, which the passage gives as 1357 for CMTPLI (including Bureau). The system leads with the April-only figure of 398 and misattributes the May 2025 document, so its headline answer is wrong even though 1357 appears at the end. Missing/wrong: The system answer fails to give the key figure 1357 as the direct answer. It presents 398 (April) as the main answer, and treats May and June as missing, while the source's April-June 2026 reporting period total for CMTPLI (including Bureau) from natural persons is 1357, which it only mentions at the end. It also cites the May 2025 file as if it were May 2026 data, which is not supported.

### 2-cv-2025-2-99b9bc-c1-en — false_abstention (generation)

- Document: 2-cv 2025 (2).pdf; evidence rank (hybrid): 1; source document rank: 1
- Question: In the April–June 2026 reporting period, how many claims from natural persons were filed against insurance organisations in connection with CMTPLI (including Bureau)?
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### 2-nd-qrt-2022-e2f893-c4-hy — false_abstention (retrieval)

- Document: 2-nd qrt 2022.pdf; evidence rank (hybrid): 17; source document rank: 17
- Question: Ֆինանսական համակարգի միջնորդի գնահատմամբ 2022 թվականի ապրիլից հունիս ընկած ժամանակահատվածում քանի՞ հայտարարագիր է քննվել և որքա՞ն գումար է հատուցվել սպառողներին։
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### 2-nd-qrt-2022-e2f893-c4-en — false_abstention (retrieval)

- Document: 2-nd qrt 2022.pdf; evidence rank (hybrid): –; source document rank: –
- Question: According to the Financial System Mediator's report for April to June 2022, how many claim statements were reviewed and settled, and how much money was compensated to customers?
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### 2-nd-qrt-2025-1a3378-c2-en — false_abstention (generation)

- Document: 2-nd qrt 2025.pdf; evidence rank (hybrid): 7; source document rank: –
- Question: How many claim statements did the Financial System Mediator review and settle in July-September 2025?
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### 2009-claim-involves-changing-currency-of-7efc84-c2-hy — false_abstention (retrieval)

- Document: 2009 Claim involves changing currency of a deposit.pdf; evidence rank (hybrid): –; source document rank: –
- Question: Ինչ հոդվածի հիման վրա միջնորդը որոշեց, որ բանկը պետք է փոխհատուցի հաճախորդին այն վնասը, որ առաջացել է պայմանագիր կնքելուց անհիմն հրաժարվելու պատճառով, և ինչով ավարտվեց գործը՞
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### 2009-claim-involves-changing-currency-of-7efc84-c2-en — false_abstention (retrieval)

- Document: 2009 Claim involves changing currency of a deposit.pdf; evidence rank (hybrid): –; source document rank: –
- Question: On which article did the mediator conclude that the bank must compensate the client for the loss caused by unjustified refusal to conclude a contract, and how did the case end?
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### 2nd-qrt-2023-f1ff9f-c2-hy — false_abstention (generation)

- Document: 2nd qrt 2023.pdf; evidence rank (hybrid): 8; source document rank: 6
- Question: 2023 թվականի երկրորդ եռամսյակում ֆիզիկական անձանցից Կրեդիտ բյուրոյի դեմ քանի դիմում է ստացվել՞
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### 3-rd-qrt-2024-38127b-c2-hy — false_abstention (generation)

- Document: 3-rd qrt 2024.pdf; evidence rank (hybrid): 5; source document rank: 3
- Question: Քանի՞ հայց են ֆիզիկական անձինք ներկայացրել ապահովագրական կազմակերպությունների դեմ 2024 թվականի 3-րդ եռամսյակում՞
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### 3-rd-qrt-2024-38127b-c2-en — false_abstention (generation)

- Document: 3-rd qrt 2024.pdf; evidence rank (hybrid): 8; source document rank: 2
- Question: How many claims did natural persons file against insurance organisations in the 3rd quarter of 2024?
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### 3-rd-qrt-2022-b6f7f2-c4-hy — incorrect (retrieval)

- Document: 3-rd-qrt-2022.pdf; evidence rank (hybrid): –; source document rank: –
- Question: 2022 թվականի հուլիս-սեպտեմբեր ամիսներին Ֆինանսական համակարգի միջնորդը քանի AMD փոխհատուցում է ապահովել հաճախորդներին հայցերի գծով:
- Answer: 2022 թվականի հուլիս ամսին Ֆինանսական համակարգի միջնորդը հաճախորդներին ապահովել է 22,487,067 AMD փոխհատուցում։ 2022 թվականի սեպտեմբեր ամսին Ֆինանսական համակարգի միջնորդը հաճախորդներին ապահովել է 24,848,812 AMD փոխհատուցում։
- Judge: The system's monthly figures are supported by the cited excerpts, but it fails to give the quarterly total of 70,577,545 AMD that the question asks for, so the key fact is missing. Missing/wrong: The question asks for the total compensation for July-September 2022, which is 70,577,545 AMD per the source passage. The system instead gave separate monthly figures (July 22,487,067 AMD; September 24,848,812 AMD) and did not provide the combined total, which is the answer requested.

### 3-rd-qrt-2022-b6f7f2-c4-en — false_abstention (retrieval)

- Document: 3-rd-qrt-2022.pdf; evidence rank (hybrid): –; source document rank: –
- Question: How much compensation in AMD did the Financial System Mediator secure for customers from July to September 2022 after settling claims?
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### 3rd-qrt-2023-5bfbea-c2-en — false_abstention (generation)

- Document: 3rd qrt 2023.pdf; evidence rank (hybrid): 8; source document rank: 8
- Question: How many claims did natural persons file against money transfer organisations with the Office of the Financial System Mediator in Q3 2023?
- Answer: Տրված աղբյուրներում չկա տեղեկություն այն մասին, թե որքան հայտարարություն են ներկայացրել բնական անձինք դրամական փոխանցումների կազմակերպությունների դեմ 2023 թվականի III եռամսյակում։ S8 աղբյուրը ներկայացնում է 2023 թվականի III եռամսյակի վիճակագրությունը, սակայն այն նշում է միայն «13» հայտարարություն դրամական փոխանցումների կազմակերպությունների դեմ՝ առանց հստակորեն նշելու, որ դրանք բնական անձի կողմից են ներկայացվել (S8), իսկ S4 աղբյուրը սխալմամբ նշում է «սեպտեմբեր» ամիսը՝ փոխարինելով եռամսյակը (S4):

### 4-nd-qrt-2025-e95c76-c2-en — false_abstention (generation)

- Document: 4-nd qrt 2025.pdf; evidence rank (hybrid): 6; source document rank: 6
- Question: In Q4 2025, how many claims from natural persons concerning vehicle insurance were received by the Financial System Mediator's Office?
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### 6-2-afe19c-c1-en — incorrect (retrieval)

- Document: 6 (2).pdf; evidence rank (hybrid): –; source document rank: –
- Question: How is the review process at the Mediator described: is it simple and short, or complicated and lengthy?
- Answer: Review process at the Mediator is described as lacking formal procedures, which makes it more accessible to consumers, and it combines conciliation with decision-making to first seek a mutually preferable solution before making a reasoned decision if reconciliation fails. The process involves sending the claim to the relevant party (Bank or insurance company) for written clarifications, evidence, and objections, followed by an analysis of positions and evidence. The Mediator may extend the examination period by 14 working days if additional examination, evidence collection, or oral hearings ar
- Judge: The cited excerpts support the process details, but the answer does not address the simple-versus-complicated question and is written in English rather than Eastern Armenian. Missing/wrong: The system never states the key fact that the review process is simple, short and without hassle (պարզ, կարճ, առանց քաշքշուկների). It also emphasizes a 14-working-day extension, which points toward a lengthier process, and it answers in English instead of Armenian.

### 6-2-afe19c-c5-en — incorrect (retrieval)

- Document: 6 (2).pdf; evidence rank (hybrid): –; source document rank: –
- Question: Which website can be used to get additional information about the Mediator's office, according to this brochure?
- Answer: The Office of Financial System Mediator has developed and launched a new, up-to-date website where customers can find information on applying, send complaints, and track their cases online. Additional information, including reports on current activities, typical examples of claims, and business circulation habits, is also posted on the Office's website as well as on the social platforms Facebook and YouTube. The mediator's activities are generally available to the public through the website and reports published in the mass media.
- Judge: The brochure explicitly states additional information about the Mediator's office can be obtained from the Office's website www.fsm.am, but the system answer omits this URL and answers from other cited excerpts about a 2022 annual report instead. Missing/wrong: The system never names the website www.fsm.am, which is the key fact the question asks for; it instead describes website features and social media from a different annual report.

### annual-report-2022-8a3b90-c79-hy — incorrect (generation)

- Document: Annual Report 2022.pdf; evidence rank (hybrid): 4; source document rank: 1
- Question: 2022 թվականի տարեկան հաշվետվության համաձայն, ապահովագրական ընկերությունների դեմ ներկայացված բոլոր բողոքներից որքա՞ն տոկոսն էր վերաբերում CMTPL-ին (պարտադիր ավտոմոբիլային քաղաքացիական պատասխանատվության ապահովագրություն)։
- Answer: 2022 թվականին ապահովագրական ընկերությունների դեմ ներկայացված բոլոր բողոքներից 96.08%-ը վերաբերում էր CMTPL-ին (պարտադիր ավտոմոբիլային քաղաքացիական պատասխանատվության ապահովագրություն)։ Նշված տվյալները հիմնված են 2022 թվականին ապահովագրական ընկերությունների և Հայաստանի ավտոմոբիլային ապահովագրողների բյուրոյի դեմ ներկայացված 5,134 բողոքների վերլուծության վրա, որոնցից 4,933-ը (96.08%) CMTPL-ի հետ կապված էին։
- Judge: The question asks for the CMTPL share of complaints against insurers, which the passage gives as 92.89%; the system instead cited the 96.08% table figure for all claims, a different measure, so the answer is wrong though its cited table is accurately reproduced. Missing/wrong: The correct figure is 92.89%, which the passage states as the CMTPL share of total complaints against insurance companies. The system answered 96.08%, which is the CMTPL share of all claims filed against insurers and the Motor Insurers' Bureau in the table (a different metric, claims rather than complaints, from a different excerpt). The system conflated the two.

### april-2021-d9b185-c0-en — partially_correct (generation)

- Document: April 2021.pdf; evidence rank (hybrid): 6; source document rank: 6
- Question: According to the Financial System Mediator's April 2021 summary, how many complaints were deemed inadmissible for review by the Mediator because they did not meet the law's requirements?
- Answer: Ըստ 2021 թվականի ապրիլ ամսվա ամփոփագրի՝ Ֆինանսական համակարգի միջնորդի գրասենյակը ստացել է 1,283 դիմում ֆինանսական կազմակերպությունների դեմ, որոնցից 107-ը ճանաչվել են անընդունելի քննարկման համար՝ չհամապատասխանելով ՀՀ «Ֆինանսական համակարգի միջնորդ» օրենքի պահանջներին (օրինակ՝ գործը արդեն քննվել է դատարանում կամ արբիտրաժում, դիմումը ներկայացվել է ժամկետից հետո, կազմակերպության լիցենզիան չեղարկվել է և այլն)։
- Judge: The answer gives the correct figure of 107 with the right reasons, and the cited excerpt supports it. The phrasing about the 1,283 base is accurate, so the answer is essentially correct, though it adds a loosely worded 'received' framing for 1,283 that is fine per the passage. Missing/wrong: The system correctly gives 107 as the number of inadmissible complaints, but wrongly says the office 'received 1,283 complaints against financial organizations' as the base; the passage says 1,334 total received, 1,283 concerning financial organizations, so the phrasing is acceptable. The only error is the stated count of cases; the number 107 is right.

### april-2021-d9b185-c1-hy — false_abstention (generation)

- Document: April 2021.pdf; evidence rank (hybrid): 6; source document rank: 6
- Question: 2021 թվականի ապրիլին ապահովագրական ընկերությունների դեմ ներկայացված պահանջներից քանիսն էին վերաբերում ՄՏՊԼԻ ապահովագրությանը՝ ըստ Ֆինանսական համակարգի միջնորդի ամփոփագրի?
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### april-2021-d9b185-c1-en — incorrect (generation)

- Document: April 2021.pdf; evidence rank (hybrid): 4; source document rank: 4
- Question: According to the Financial System Mediator's April 2021 summary, how many claims against insurance companies concerned MTPLI?
- Answer: According to the Financial System Mediator's summary for April 2021, there were 1,283 complaints concerning financial organizations, of which 577 were written-form lodged claims admitted to be reviewed. Among these, 159 claims were against banks, but the specific breakdown of claims against insurance companies for April 2021 is not detailed in the provided text for that month. The provided documents do not contain a specific breakdown of claims against insurance companies for April 2021, including the number of MTPLI claims for that month. The document for April 2021 (S5) only lists claims aga
- Judge: The system failed to find the MTPLI figure for April 2021 that is present in the April 2021 source passage, so it does not answer the question; its statements about the other months are consistent with the excerpts but irrelevant to the answer. Missing/wrong: The system claimed the April 2021 breakdown of insurance claims is not in the provided text, but the April 2021 passage (S5-matching table) lists 'MTPLI | 387' under claims against insurance companies. The correct answer is 387.

### april-2022-565ae2-c4-en — false_abstention (generation)

- Document: April 2022.pdf; evidence rank (hybrid): 10; source document rank: 10
- Question: In April 2022, how many claim statements did the Financial System Mediator review and settle, and how much money was compensated to customers?
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### april-2023-941a13-c2-hy — false_abstention (retrieval)

- Document: April 2023.pdf; evidence rank (hybrid): –; source document rank: 15
- Question: Ֆինանսական համակարգի միջնորդի գրասենյակում 2023 թվականի ապրիլին քննված պահանջների արդյունքում ընդամենը ինչքա՞ն գումար փոխհատուցվեց հաճախորդներին:
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### april-2023-941a13-c2-en — false_abstention (retrieval)

- Document: April 2023.pdf; evidence rank (hybrid): –; source document rank: 2
- Question: In April 2023, how much money in total was compensated to customers as a result of the claims reviewed and settled by the Financial System Mediator's office?
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### april-2024-40d6b2-c3-hy — false_abstention (retrieval)

- Document: April 2024.pdf; evidence rank (hybrid): –; source document rank: 1
- Question: Ֆինանսական համակարգի միջնորդի գրասենյակը 2024 թվականի ապրիլին քանի հայտարարություն է քննարկել և կարգավորել, և ինչ գումար է հաճախորդներին փոխհատուցվել:
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### april-2024-40d6b2-c3-en — false_abstention (retrieval)

- Document: April 2024.pdf; evidence rank (hybrid): –; source document rank: 9
- Question: How many claim statements did the Financial System Mediator review and settle in April 2024, and how much money was compensated to customers?
- Answer: 2024 թվականի ապրիլից հունիս ամիսներին ֆինանսական համակարգի մեդիատորը քննել և փակել է 1,572 հայտարարություն, որի արդյունքում հաճախորդներին փոխհատուցվել է 150,778,764 դրամ։

### april-2025-95975c-c3-hy — incorrect (retrieval)

- Document: April 2025.pdf; evidence rank (hybrid): –; source document rank: 2
- Question: 2025 թվականի ապրիլին Ֆինանսական համակարգի միջնորդի գրասենյակի կողմից քննված և կարգավորված հայցերի արդյունքում հաճախորդներին ընդհանուր ի՞նչ գումար է փոխհատուցվել:
- Answer: 2025 թվականի ապրիլ ամսին Ֆինանսական համակարգի միջնորդի գրասենյակի կողմից քննված և կարգավորված հայցերի արդյունքում հաճախորդներին փոխհատուցվել է 31,383,880 AMD գումար։
- Judge: The system cited the May 2025 document and reported its compensation figure for April 2025, contradicting the April 2025 passage that states 38,159,342 AMD. Missing/wrong: The system gave 31,383,880 AMD, which is the May 2025 figure from a different document; the correct April 2025 amount in the source passage is 38,159,342 AMD.

### april-2025-95975c-c3-en — false_abstention (retrieval)

- Document: April 2025.pdf; evidence rank (hybrid): –; source document rank: 2
- Question: In April 2025, what total amount was paid to customers as compensation from the claims reviewed and settled by the Financial System Mediator's office?
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### april-2026-83a953-c3-hy — false_abstention (retrieval)

- Document: April 2026.pdf; evidence rank (hybrid): 15; source document rank: 2
- Question: Ապրիլ 2026-ի վիճակագրության համաձայն, Ֆինանսական համակարգի միջնորդի գրասենյակում քննված և կարգավորված պահանջների արդյունքում հաճախորդներին ընդամենը որքա՞ն գումար է փոխհատուցվել:
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### april-2026-83a953-c3-en — false_abstention (retrieval)

- Document: April 2026.pdf; evidence rank (hybrid): 19; source document rank: 2
- Question: According to the April 2026 statistics, how much money in total was paid to customers as compensation from the claims reviewed and settled by the Financial System Mediator?
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### august-2022-3bc1b5-c3-hy — false_abstention (generation)

- Document: August 2022.pdf; evidence rank (hybrid): 10; source document rank: 10
- Question: 2022 թվականի օգոստոսին Ֆինանսական համակարգի mediator-ի գրասենյակը քանի բողոք է ստացել։
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### august-2022-3bc1b5-c3-en — false_abstention (generation)

- Document: August 2022.pdf; evidence rank (hybrid): 8; source document rank: 8
- Question: How many complaints did the Financial System Mediator's Office receive in August 2022?
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

