# Q&A accuracy report

- Dataset: `qa_fsm_laws_v1.jsonl` (488 items: 482 answerable, 6 out-of-scope)
- Generator: `qwen/qwen3.5-9b`; judge: `anthropic/claude-haiku-5.5`; time: 2026-12-06T21:23:13+00:00
- Estimated cost (USD): 0.178

## Headline

| Metric | Value |
|---|---|
| accuracy | 0.527 |
| strict_accuracy | 0.390 |
| answered_rate | 0.826 |
| false_abstention_rate | 0.174 |
| correct_abstention_rate | 1.000 |
| faithful_rate | 0.435 |
| cites_source_document_rate | 0.879 |
| cites_evidence_rate | 0.839 |
| numeric_facts_rate | 0.767 |
| armenian_answer_rate | 1.000 |
| judge_language_good_rate | 0.704 |
| repair_rate | 0.003 |
| infrastructure_errors | 0 |

`accuracy` counts correct = 1, partially correct = 0.5, wrong or abstained = 0 over answerable items.

## Outcomes and failure stage

| Outcome | Count |
|---|---|
| correct | 188 |
| correct_abstention | 6 |
| false_abstention | 84 |
| incorrect | 78 |
| partially_correct | 132 |

Failure stage: `retrieval` = the evidence chunk was not in the hybrid top 10; `generation` = it was retrieved but the answer was wrong or abstained.

| Stage | Count |
|---|---|
| generation | 186 |
| retrieval | 108 |

## Retrieval (rank of the first chunk containing the expected evidence)

| Variant | target | R@1 | R@5 | R@10 | R@20 | MRR |
|---|---|---|---|---|---|---|
| dense | evidence | 0.446 | 0.672 | 0.772 | 0.859 | 0.551 |
| dense | document | 0.585 | 0.770 | 0.855 | 0.919 | 0.670 |
| lexical | evidence | 0.083 | 0.145 | 0.166 | 0.239 | 0.113 |
| lexical | document | 0.143 | 0.274 | 0.378 | 0.541 | 0.213 |
| hybrid | evidence | 0.334 | 0.639 | 0.772 | 0.859 | 0.468 |
| hybrid | document | 0.500 | 0.761 | 0.859 | 0.919 | 0.614 |

Latency per answer (s): p50 3.320, p95 7.340, max 84.570. Mean generator prompt: 3718 tokens.

## Breakdown

| language | n | accuracy | strict_accuracy | answered_rate | faithful_rate | hybrid_evidence_recall@10 |
|---|---|---|---|---|---|---|
| en | 241 | 0.485 | 0.344 | 0.805 | 0.412 | 0.772 |
| hy | 247 | 0.568 | 0.436 | 0.846 | 0.456 | 0.772 |

| category | n | accuracy | strict_accuracy | answered_rate | faithful_rate | hybrid_evidence_recall@10 |
|---|---|---|---|---|---|---|
| abstention | 6 | – | – | – | – | – |
| date | 22 | 0.568 | 0.500 | 0.727 | 0.625 | 0.909 |
| definition | 12 | 0.500 | 0.167 | 0.917 | 0.273 | 0.917 |
| entity | 10 | 0.650 | 0.500 | 1.000 | 0.400 | 0.600 |
| fact | 50 | 0.550 | 0.280 | 0.920 | 0.261 | 0.960 |
| number | 338 | 0.499 | 0.396 | 0.790 | 0.487 | 0.716 |
| procedure | 50 | 0.660 | 0.440 | 0.960 | 0.292 | 0.900 |

| knowledge base | n | accuracy | strict_accuracy | answered_rate | faithful_rate | hybrid_evidence_recall@10 |
|---|---|---|---|---|---|---|
| FSM-docs | 478 | 0.523 | 0.385 | 0.824 | 0.429 | 0.770 |
| FSM-docs, Օրենքներ | 6 | – | – | – | – | – |
| Օրենքներ | 4 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |

## Weakest documents (lowest accuracy first)

| document | n | accuracy | strict_accuracy | answered_rate | faithful_rate | hybrid_evidence_recall@10 |
|---|---|---|---|---|---|---|
| 1-st qrt 2024.pdf | 2 | 0.000 | 0.000 | 0.500 | 0.000 | 0.500 |
| 1-st qrt 2025.pdf | 2 | 0.000 | 0.000 | 1.000 | 0.000 | 0.500 |
| 2nd qrt 2023.pdf | 2 | 0.000 | 0.000 | 1.000 | 0.000 | 0.500 |
| 3-rd qrt 2024.pdf | 2 | 0.000 | 0.000 | 1.000 | 0.000 | 1.000 |
| April 2023.pdf | 2 | 0.000 | 0.000 | 1.000 | 0.000 | 0.000 |
| April 2024.pdf | 2 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| April 2025.pdf | 2 | 0.000 | 0.000 | 1.000 | 0.000 | 0.000 |
| April 2026.pdf | 2 | 0.000 | 0.000 | 1.000 | 0.000 | 0.000 |
| August 2024.pdf | 2 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| August 2025.pdf | 2 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| August 2026.pdf | 2 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| December 2022.pdf | 2 | 0.000 | 0.000 | 0.500 | 1.000 | 0.000 |
| December 2024.pdf | 2 | 0.000 | 0.000 | 1.000 | 0.000 | 0.500 |
| December 2025.pdf | 2 | 0.000 | 0.000 | 0.500 | 1.000 | 0.000 |
| February 2024.pdf | 2 | 0.000 | 0.000 | 0.500 | 0.000 | 0.000 |
| February 2025.pdf | 2 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| January 2025 (1).pdf | 2 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| January 2025.pdf | 2 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| January_2024.pdf | 2 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| July 2023.pdf | 2 | 0.000 | 0.000 | 0.500 | 0.000 | 0.000 |
| July 2025.pdf | 2 | 0.000 | 0.000 | 1.000 | 0.500 | 0.000 |
| July 2026.pdf | 2 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| June 2022.pdf | 4 | 0.000 | 0.000 | 0.500 | 0.000 | 0.750 |
| June 2023.pdf | 2 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| June 2025.pdf | 2 | 0.000 | 0.000 | 0.500 | 1.000 | 0.000 |

## Failed or partial items (294; first 40)

### 1-1-ab11ca-c5-en — false_abstention (generation)

- Document: 1 (1).pdf; evidence rank (hybrid): 7; source document rank: 2
- Question: How many times of entering a wrong PIN code can cause an ATM to seize a payment card?
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### 1-st-qrt-2024-733f18-c2-hy — incorrect (retrieval)

- Document: 1-st qrt 2024.pdf; evidence rank (hybrid): 11; source document rank: 1
- Question: 2024 թվականի առաջին եռամսյակում ֆիզիկական անձանցից քանի՞ պահանջ է ստացվել փողի փոխանցման կազմակերպությունների դեմ։
- Answer: 2024 թվականի առաջին եռամսյակում (հունվար-մարտ) ֆինանսական համակարգի մեկնաբանի գրասենյակը ստացել է 4,648 բողոք և 1,851 պահանջ։ Մարտ ամսվա տվյալներով՝ փողի փոխանցման կազմակերպությունների դեմ ներկայացվել է 4 ֆիզիկական անձանց պահանջ։ Ապրիլ ամսվա ընթացքում այդ տեսակի պահանջների քանակը կազմել է 2։ Հունիս ամսվա վերջնական տվյալներում փողի փոխանցման կազմակերպությունների դեմ գրանցվել է 3 ֆիզիկական անձանց պահանջ։
- Judge: The quarterly source directly states 15 natural-person claims against money transfer organisations, but the system answered with monthly figures from other documents that do not add up to the quarterly total, and its cited monthly excerpts do not support its stated answers (for example, the June excerpt shows 3 but describes May data). Missing/wrong: The correct answer is 15 natural-person claims against money transfer organisations in Q1 2024 (from the Q1 quarterly document). The system instead cited monthly documents (March, April, June) and summed or mixed them incorrectly, giving 4, 2, and 3 and not the quarterly total; it also cited the 4,648 complaints / 1,851 claims figures, which do not answer the question.

### 1-st-qrt-2024-733f18-c2-en — false_abstention (generation)

- Document: 1-st qrt 2024.pdf; evidence rank (hybrid): 8; source document rank: 1
- Question: How many claims from natural persons were received against money transfer organisations in the first quarter of 2024?
- Answer: Փաստաթղթերում առկա տվյալները չեն նշում դրամական հոսքի կազմակերպությունների (money transfer organizations) դեմ բողոքների քանակը միայն առաջին եռամսյակի ընթացքում։

### 1-st-qrt-2025-2-73820b-c2-en — incorrect (generation)

- Document: 1-st qrt 2025 (2).pdf; evidence rank (hybrid): 3; source document rank: 3
- Question: In Q1 2025, how many claims from natural persons against insurance organisations concerned CMTPLI (including Bureau) at the Financial System Mediator's Office?
- Answer: 2025 թվականի առաջին եռամսյակում ֆինանսական համակարգի միջնորդի գրասենյակը ստացել է 1443 բողոք, որոնք վերաբերում են անձանց կողմից ներկայացված CMTPLI (ներառյալ Բյուրո) հարցերին։
- Judge: The system cited a different version of the report whose figures differ from the source passage, so its number 1443 is wrong for the document the question refers to; the passage gives 1618. Missing/wrong: The system answered 1443, taken from a different document (1-st qrt 2025.pdf) which shows different figures. The correct answer per the source passage (1-st qrt 2025 (2).pdf) is 1618 claims from natural persons against insurance organisations concerning CMTPLI (including Bureau).

### 1-st-qrt-2025-2-73820b-c3-hy — false_abstention (retrieval)

- Document: 1-st qrt 2025 (2).pdf; evidence rank (hybrid): 20; source document rank: 11
- Question: Ֆինանսական համակարգի միջնորդը 2025 թվականի հունվար-մարտ ամիսներին քանի հայտարարագիր է քննարկել և կարգավորել, և որքան գումար է փոխհատուցվել հաճախորդներին:
- Answer: Տրված փաստաթղթերում (S1-S8) պարունակվում է միայն այն տեղեկությունը, որ հաճախորդները կարող են դիմել ֆինանսական համակարգի միջնորդին իրենց խնդիրներով, սակայն բացակայում են կոնկրետ թվեր հայտարարագրերի քննարկման և կարգավորման վերաբերյալ։ Փաստաթղթերի մեջ նշված չէ 2025 թվականի հունվար-մարտ ամիսների ընթացքում քննարկված կամ կարգավորված հայտարարագրերի քանակը։ Բացի այդ, աղբյուրներում չկա տեղեկատվություն փոխհատուցված գումարների ծավալի մասին։

### 1-st-qrt-2025-2-73820b-c3-en — partially_correct (generation)

- Document: 1-st qrt 2025 (2).pdf; evidence rank (hybrid): 1; source document rank: 1
- Question: How many claim statements did the Financial System Mediator review and settle in January-March 2025, and how much money was compensated to customers?
- Answer: 2025 թվականի հունվար-մարտ ամիսներին Բանկային համակարգի միջնորդը դիտարկեց և կարգավորեց 1,706 բողոքի նախագծեր։ Այդ ընթացքում հաճախորդներին վճարվեց 102,461,170 դրամ։
- Judge: The numbers 1,706 claims and 102,461,170 AMD match the passage, but the mediator's name is wrong and the claim-statement term is mistranslated, making the Armenian answer partially inaccurate; the cited excerpt supports the figures but not the 'Banking system' label. Missing/wrong: The system names the mediator as the 'Banking system mediator' (Բանկային համակարգի միջնորդ) instead of the 'Financial System Mediator' (Ֆինանսական համակարգի միջնորդ) stated in the source; it also translates claim statements as 'բողոքի նախագծեր' (complaint drafts) rather than 'հայտարարագրեր/դիմումներ', and says 'վճարվեց' rather than compensated, though the figures 1,706 and 102,461,170 AMD are correct.

### 1-st-qrt-2025-9c7154-c2-hy — incorrect (retrieval)

- Document: 1-st qrt 2025.pdf; evidence rank (hybrid): 18; source document rank: 2
- Question: 2025 թվականի 1-ին եռամսյակում ֆիզիկական անձինք քանի՞ հայց են ներկայացրել ապահովագրական կազմակերպությունների դեմ՝ առողջության ապահովագրության հետ կապված՞
- Answer: Ֆիզիկական անձանց կողմից 2025 թվականի հունվարին ներկայացված առողջության ապահովագրության հետ կապված հայցերի քանակը 9 էր, իսկ փետրվարին՝ 10: Մարտ ամսվա տվյալները չեն հասանելի՝ առողջության ապահովագրության հատուկ բաժանման բացակայության պատճառով, ինչը թույլ չի տալիս համառոտել եռամսյակային ցուցանիշը: Նշենք, որ 2025 թվականի առաջին եռամսյակի ընդհանուր վիճակագրությունը (հունվար-մարտ) ներկայացնող փաստաթղթում (S2) հայցերի ընդհանուր քանակը 1,774 է, սակայն այնտեղ բացակայում են ապահովագրական ծառայությունների ըստ տեսակի մանրամասները: Այսպիսով, հաստատված է միայն հունվարի և փետրվարի ամիսների տվյալները, իսկ մարտ
- Judge: The source passage directly states 35 natural-person claims for health insurance, but the system missed this and gave unsupported monthly figures and claims about missing data that contradict the quarterly passage. Missing/wrong: The correct answer is 35 natural-person claims against insurers for health insurance in Q1 2025 (from the Health insurance row in the source passage). The system instead cited monthly figures of 9 for January and 10 for February from other documents, claimed March data is unavailable, and never gave the figure 35.

### 1-st-qrt-2025-9c7154-c2-en — incorrect (generation)

- Document: 1-st qrt 2025.pdf; evidence rank (hybrid): 9; source document rank: 1
- Question: In Q1 2025, how many claims did natural persons file against insurance organisations in connection with health insurance?
- Answer: 2025 թվականի առաջին եռամսյակում (հունվար-մարտ) ֆինանսական համակարգի միջնորդի գրասենյակը ստացել է 1,774 պահանջ: Այդ ընթացքում բնականոն անձինք առողջապահական վստահության հարցով դիմել են 1522 պահանջով: Ըստ S6 փաստաթղթի՝ հունվարի ամսվա տվյալներով այդ կատեգորիայով ներկայացվել է 35 պահանջ, իսկ S7-ում ապրիլի տվյալները չեն համընկնում Q1-ի հետ: Հետևաբար, Q1 2025-ի համար առողջապահական վստահության հարցով ներկայացված պահանջների ընդհանուր քանակը 1,522 է:
- Judge: The system's final answer of 1,522 misreads the table, which lists 35 for health insurance; 1,522 is the overall insurance total, so the key fact is wrong. Its claims are partly supported by the cited excerpts but the conclusion is not supported by them. Missing/wrong: The correct answer is 35 claims by natural persons against insurance organisations for health insurance (S4 shows 'Health insurance; Natural person: 35'). The system instead gave 1522, which is the total for all insurance organisation claims by natural persons, and it wrongly summed/attributed figures from other documents (January and April monthly reports) that are not the Q1 total. The system also contradicts itself by stating 35 in step [3] and then concluding 1,522.

### 1st-quarter-fd51d7-c4-hy — incorrect (generation)

- Document: 1st quarter.pdf; evidence rank (hybrid): 6; source document rank: 6
- Question: Ֆինանսական համակարգի միջնորդի կողմից 2022 թվականի հունվար-մարտ ամիսներին քննված և կարգավորված հայտարարությունների ընդհանուր քանակը որքա՞ն է և հաճախորդներին ինչ գումար է փոխհատուցվել։
- Answer: 2022 թվականի հունվար ամսին Ֆինանսական համակարգի միջնորդը քննել և կարգավորել է 388 հայտարարություն, որի արդյունքում հաճախորդներին վճարվել է 20,308,431 դրամ։ Մարտ ամսվա տվյալներով քննված և կարգավորված հայտարարությունների քանակը կազմել է 654, իսկ հաճախորդներին փոխհատուցված գումարը՝ 34,077,050 դրամ։ Հունվար-մարտ ամիսների ընթացքում ընդհանուր առմամբ քննվել և կարգավորվել են 1,593 հայտարարություն, ինչի հետևանքով հաճախորդներին փոխհատուցվել է 85,281,849 դրամ։
- Judge: The system's final answer relies on the 2023 quarterly report rather than the 2022 data requested, so the total claims and compensation figures are incorrect. Its monthly figures are supported by the cited January and March 2022 excerpts, but they do not add up to the requested quarterly total and it never gives the correct 1,526 and 80,445,421 AMD figures. Missing/wrong: The system answered with 1,593 claims and 85,281,849 AMD, taken from the JANUARY-MARCH 2023 document, which covers a different year. The correct figures for January-March 2022 are 1,526 claims and 80,445,421 AMD, given in the 1st quarter.pdf passage. The system also used the currency 'դրամ' where the source says AMD, which is acceptable, but the numbers are wrong.

### 1st-quarter-fd51d7-c4-en — incorrect (retrieval)

- Document: 1st quarter.pdf; evidence rank (hybrid): 19; source document rank: 19
- Question: How many claim statements did the Financial System Mediator review and settle from January to March 2022, and how much money was compensated to customers?
- Answer: 2022 թվականի հունվարին ֆինանսական համակարգի միջնորդը դիտարկեց և կարգավորեց 388 պահանջ, որի արդյունքում հաճախորդներին վճարվեց 20,308,431 դրամ։ 2022 թվականի մարտին միջնորդը դիտարկեց և կարգավորեց 654 պահանջ, որի արդյունքում հաճախորդներին վճարվեց 34,077,050 դրամ։ 2022 թվականի մայիսին միջնորդը դիտարկեց և կարգավորեց 547 պահանջ, որի արդյունքում հաճախորդներին վճարվեց 33,878,249 դրամ։ Այսպիսով, 2022 թվականի հունվարից մարտ ամիսներին ֆինանսական համակարգի միջնորդը ընդհանուր առմամբ դիտարկեց և կարգավորեց 1,589 (388 + 654 + 547) պահանջ։ Այդ ընթացքում հաճախորդներին ընդհանուր առմամբ վճարվեց 88,263,730 դրամ (20
- Judge: The question asks for the January to March total, which the passage gives as 1,526 claims and 80,445,421 AMD; the system instead computed a different sum using May data and gave wrong totals. The cited excerpts do not support the aggregated figures, and the system's claim that the monthly values sum to a Q1 total contradicts the passage. Missing/wrong: The system summed monthly figures from January, March, and May reports, giving 1,589 claims and 88,263,730 AMD. The source passage states the Q1 (January to March) total directly as 1,526 claim statements and 80,445,421 AMD. The system's monthly figures (388, 654, 547) are also not the Q1 totals, and the May report is outside the question's period. The answer also omits the February figure and misidentifies the period.

### 2-cv-2025-2-99b9bc-c1-hy — partially_correct (generation)

- Document: 2-cv 2025 (2).pdf; evidence rank (hybrid): 1; source document rank: 1
- Question: Ապրիլ–հունիս 2026 թվականի հաշվետու ժամանակաշրջանում ֆիզիկական անձանց քանի՞ դիմում է ներկայացվել ապահովագրական կազմակերպությունների դեմ՝ ՔՄՏՊԼԻ (այդ թվում՝ Բյուրո) հետ կապված:
- Answer: 2026 թվականի ապրիլ-հունիս ամիսների հաշվետու ժամանակաշրջանում ֆիզիկական անձանց կողմից ներկայացված դիմումների ընդհանուր քանակը ապահովագրական կազմակերպությունների դեմ՝ ՔՄՏՊԼԻ (այդ թվում՝ Բյուրո) հետ կապված, կազմել է 1357 դեպք։ Այս տվյալները հաստատվում են նաև առանձին ամսվա հաշվետվություններով. ապրիլ ամսվա ընթացքում գրանցվել է 398 դիմում, մայիսին՝ 381 դիմում, իսկ հունիսին՝ 1357 դիմում (S6, S7, S1)։ Նշենք, որ S1 աղբյուրում նշված 1357 թիվը համապատասխանում է ամբողջական վարկանիշին, իսկ S6 և S7 աղբյուրներում տրված են առանձին ամիսների տվյալներ, որոնք պետք է համադրել համապատասխան հաշվետվության համար։ Համա
- Judge: The final number 1357 matches the passage, but the supporting monthly breakdown and the scope claim are not supported by the cited excerpts and partly contradict them. Missing/wrong: The headline figure 1357 is correct, but the answer misattributes monthly data: it says June had 1357 claims, while 1357 is the April–June total from S1 and S6/S7 are separate April and May documents (S7 is dated May 2025). It also wrongly says 1357 covers all claims received by the mediator, when it covers only natural-person claims against insurers related to CMTPLI (including Bureau).

### 2-cv-2025-2-99b9bc-c1-en — incorrect (generation)

- Document: 2-cv 2025 (2).pdf; evidence rank (hybrid): 1; source document rank: 1
- Question: In the April–June 2026 reporting period, how many claims from natural persons were filed against insurance organisations in connection with CMTPLI (including Bureau)?
- Answer: Մարտ 2026-ի ընթացքում բնականոն անձինց կողմից դիմումները ապահովագրական կազմակերպությունների նկատմամբ CMTPLI (ներառյալ Bureau)-ի հետ կապված հարցերով կազմել են 381: Ապրիլ 2026-ի ընթացքում նույն տեսակի դիմումների քանակը եղել է 1524: Մայիս 2026-ի ընթացքում գրանցվել են 577 դիմում, որոնց մեծ մասը վերաբերում էր CMTPLI-ին (513 դեպք): Հունիս 2026-ի ընթացքում CMTPLI (ներառյալ Bureau) կատեգորիայի դիմումները կազմել են 513: Ընդհանուր առմամբ, Ապրիլ-Հունիս 2026 թվականների ընթացքում այս կատեգորիայով դիմումների ընդհանուր քանակը կազմում է 2558 (1524 + 513 + 513), սակայն S1 փաստաթղթում նշված ընդհանուր թիվը (1524)
- Judge: The system drew data from the wrong reporting periods and documents and misread the 1524 total as the CMTPLI figure, so it misses the key value 1357 that appears in the April–June 2026 source passage. Missing/wrong: The correct figure for April–June 2026 CMTPLI (including Bureau) claims from natural persons is 1357 (from the S1 April–June 2026 document). The system instead cited 381 (a May 2025 document), 1524 (the total for all insurance organisation claims, not CMTPLI alone), and 513 (from a June 2026 document, mislabeled as May and June), and summed them into an invented total of 2558.

### 2-nd-qrt-2022-e2f893-c4-hy — false_abstention (retrieval)

- Document: 2-nd qrt 2022.pdf; evidence rank (hybrid): 17; source document rank: 17
- Question: Ֆինանսական համակարգի միջնորդի գնահատմամբ 2022 թվականի ապրիլից հունիս ընկած ժամանակահատվածում քանի՞ հայտարարագիր է քննվել և որքա՞ն գումար է հատուցվել սպառողներին։
- Answer: Տրված փաստաթղթերում բացակայում է 2022 թվականի ապրիլից հունիս ընկած ժամանակահատվածին վերաբերող վիճակագրական տվյալները։

### 2-nd-qrt-2022-e2f893-c4-en — false_abstention (retrieval)

- Document: 2-nd qrt 2022.pdf; evidence rank (hybrid): –; source document rank: –
- Question: According to the Financial System Mediator's report for April to June 2022, how many claim statements were reviewed and settled, and how much money was compensated to customers?
- Answer: Տրված փաստաթղթերում չկա 2022 թվականի ապրիլ-հունիս ժամանակահատվածի հաշվետվությունը, որտեղ նշված կլինեն դիմումների քանակը և հատկացված գումարները։

### 2-nd-qrt-2025-1a3378-c2-hy — partially_correct (generation)

- Document: 2-nd qrt 2025.pdf; evidence rank (hybrid): 8; source document rank: –
- Question: 2025 թվականի հուլիս-սեպտեմբեր ժամանակահատվածում Ֆինանսական համակարգի միջնորդի գրասենյակը քանի՞ պահանջի հայտարարություն է քննել և կարգավորել:
- Answer: 2025 թվականի հուլիս-սեպտեմբեր ժամանակահատվածում Բանկային համակարգի միջնորդի գրասենյակը քննել և կարգավորել է 1,691 պահանջի հայտարարություն։
- Judge: The count of 1,691 claim statements for July-September is correct and is supported by the cited excerpt, but the answer misnames the office as the Banking system mediator instead of the Financial System Mediator, and cites a different quarter's document, so the naming claim is not supported. Missing/wrong: Ответ называет органом «Банковской системы» медиатора (Բանկային համակարգի միջնորդ), тогда как источник говорит о Финансовой системе (Ֆինանսական համակարգի միջնորդ). Также ответ опирается на документ за 1-й квартал 2025 года, а не на 2-й квартал.

### 2-nd-qrt-2025-1a3378-c2-en — incorrect (generation)

- Document: 2-nd qrt 2025.pdf; evidence rank (hybrid): 7; source document rank: –
- Question: How many claim statements did the Financial System Mediator review and settle in July-September 2025?
- Answer: 2025 թվականի հուլիս-սեպտեմբեր ամիսներին Բանկային համակարգի միջնորդը դիտարկել և կարգավորել է 1,601 բողոքի նախագծի։ Նշված տվյալները վերաբերում են 3-րդ եռամսյակի (հուլիս-սեպտեմբեր) 2025 թվականի զեկույցին, որտեղ նշվում է, որ հաճախորդներին վճարվել է 119,901,812 դրամ։
- Judge: The answer uses figures from a different quarter's report (3-nd qrt) rather than the cited question's source, so the count 1,601 contradicts the passage's 1,691. Its claims are faithful to the excerpt it cited, but that excerpt is the wrong document for this question. Missing/wrong: The system gave 1,601 claim statements and 119,901,812 AMD, taken from the 3rd quarter 2025 document (3-nd qrt 2025.pdf). The question concerns the 2nd quarter document (2-nd qrt 2025.pdf), where the correct figure is 1,691 claim statements and 113,528,936 AMD compensated. The system cited the wrong source document.

### 2009-claim-involves-changing-currency-of-7efc84-c0-hy — partially_correct (generation)

- Document: 2009 Claim involves changing currency of a deposit.pdf; evidence rank (hybrid): 1; source document rank: 1
- Question: Դրամական ավանդը դոլարային ավանդի փոխարկելու մերժման դեպքում, ի՞նչ գումարի փոխհատուցում էր հաճախորդը պահանջում բանկից փոխարժեքի տատանումների հետևանքով առաջացած վնասի համար:
- Answer: Հաճախորդը պահանջում էր բանկից փոխհատուցել վնասը, որը կազմում էր 63,000 դրամ, ինչպես հետևանք դրամական ավանդի դոլարային ավանդի փոխարկման մերժման։ Վնասը առաջացել էր փոխարժեքի տատանումների հետևանքով, քանի որ հաճախորդը չէր կարողանում գումարը փոխանակել այլ վայրերում՝ 100 ԱՄՆ դոլարից ավելի չվաճառելու պատճառով։ Բանկը նշել էր, որ դրամական ավանդի դոլարային ավանդի փոխարկումը պահանջում էր գումարը հանել և դրանից դուրս փոխանակել, սակայն հաճախորդը պնդում էր, որ բանկի աշխատակիցները գումարը հանել են առանց համաձայնության։ Միջնորդը համաձայնեց, որ բանկը պետք է փոխհատուցի հաճախորդին, քանի որ արտադրական փոխանակման 
- Judge: The core answer of 63,000 AMD is correct and cited, but the answer adds a mischaracterized mediator ruling (not stated as a decision in S4 beyond a legal finding) and an invented term, making several claims only loosely supported by the excerpts. Missing/wrong: Sentence [4] claims the mediator agreed the bank must compensate because the exchange transaction is a public contract and the bank cannot refuse without basis; this is roughly supported by S4, but [4] mislabels it as 'արտադրական փոխանակման գործարք' and omits that the case was closed by reconciliation. Sentence [5] says the settlement was by agreement, which is supported, but the mediator's finding is stated as a fact about the 63,000 amount rather than a claimed amount. Sentence [2] invents that exchange offices elsewhere refused due to the $100 limit being the cause of the loss; the passage says exchange offices rejected selling more than $100, which is roughly consistent but the causal framing is added. The core fact of 63,000 AMD is correct.

### 2009-claim-involves-changing-currency-of-7efc84-c2-hy — false_abstention (retrieval)

- Document: 2009 Claim involves changing currency of a deposit.pdf; evidence rank (hybrid): –; source document rank: –
- Question: Ինչ հոդվածի հիման վրա միջնորդը որոշեց, որ բանկը պետք է փոխհատուցի հաճախորդին այն վնասը, որ առաջացել է պայմանագիր կնքելուց անհիմն հրաժարվելու պատճառով, և ինչով ավարտվեց գործը՞
- Answer: Տրված փաստաթղթերում չկա տեղեկություն այն կոնկրետ դեպքի մասին, որտեղ բանկը հաճախորդին պայմանագիր կնքելուց անհիմն հրաժարվել է։

### 2009-claim-involves-changing-currency-of-7efc84-c2-en — false_abstention (retrieval)

- Document: 2009 Claim involves changing currency of a deposit.pdf; evidence rank (hybrid): –; source document rank: –
- Question: On which article did the mediator conclude that the bank must compensate the client for the loss caused by unjustified refusal to conclude a contract, and how did the case end?
- Answer: Տրված փաստաթղթերում չկա տեղեկություն, որ միջնորդը եզրակացրել է բանկի պարտավորության վերաբերյալ՝ հիմնվելով «համաձայնագիր կնքելու անարդար մերժման» (unjustified refusal to conclude a contract) գործողության վրա։

### 2nd-qrt-2023-f1ff9f-c2-hy — incorrect (generation)

- Document: 2nd qrt 2023.pdf; evidence rank (hybrid): 8; source document rank: 6
- Question: 2023 թվականի երկրորդ եռամսյակում ֆիզիկական անձանցից Կրեդիտ բյուրոյի դեմ քանի դիմում է ստացվել՞
- Answer: 2023 թվականի երկրորդ եռամսյակի (հուլիս-սեպտեմբեր) ընթացքում Կրեդիտ բյուրոյի դեմ ֆիզիկական անձանցից ստացվել է 3 դիմում։
- Judge: The question asks about Q2 2023, and the passage from the 2nd quarter 2023 report gives 4 natural person claims against Credit Bureau; the system instead used the Q3 document and reported 3, which is not supported by the cited excerpt for the requested period. Missing/wrong: The system answered 3 claims from the 3rd quarter 2023 document (S3), whereas the correct figure for Q2 2023 from the 2nd quarter document is 4 natural person claims against Credit Bureau. The system cited the wrong document and gave the wrong number.

### 2nd-qrt-2023-f1ff9f-c2-en — incorrect (retrieval)

- Document: 2nd qrt 2023.pdf; evidence rank (hybrid): 12; source document rank: 5
- Question: How many claims from natural persons against the Credit Bureau were received in Q2 2023?
- Answer: 2023 թվականի երկրորդ քառորդին (ապրիլ-հունիս) բնակչությունից ստացված վարկային գրասենյակի (Credit Bureau) դեմ հայտերի ընդհանուր քանակը կազմել է 5: Այս տվյալները համադրվում են ապրիլի և հունիսի ամսվա վիճակագրության հիման վրա, որոնց մեջ նշված է 1 և 4 հայտ համապատասխանաբար:
- Judge: The source Q2 2023 passage explicitly lists 4 natural-person claims against the Credit Bureau, but the system reported 5 by adding an April-only figure from a different document, so its main claim contradicts the cited excerpt. Missing/wrong: The correct answer is 4 (Against Credit Bureau; Natural person: 4 in the Q2 2023 document). The system answered 5, summing the April figure (1) with the quarter figure (4), which double-counts and misreads the Q2 total; it also wrongly claims the 5 is the quarter total supported by monthly data.

### 3-nd-qrt-2025-fab270-c2-en — incorrect (generation)

- Document: 3-nd qrt 2025.pdf; evidence rank (hybrid): 8; source document rank: 8
- Question: According to the Q3 2025 statistics, how many claims did natural persons file against insurance organisations in connection with vehicle insurance?
- Answer: Նշված փաստաթղթերում Q3 2025 (3-րդ եռամսյակ) վիճակագրական տվյալները հակասում են։ S2 փաստաթղթում նշված է, որ բնականոն անձանց կողմից դեպի ապահովագրական կազմակերպություններ ներկայացված ավտոմեքենաների ապահովագրմամբ կապված պահանջների թիվը կազմել է 35։ Իսկ S4 փաստաթղթում նույն ժամանակահատվածի համար նշված թիվը ավելի մեծ է՝ 37։ Այսպիսով, տվյալների համաձայնեցման բացակայության պատճառով հնարավոր չէ ճշգրիտ պատասխանել հարցին՝ հիմնվելով միայն մեկ աղբյուրի վրա։
- Judge: The Q3 2025 passage clearly lists 35 natural-person claims for vehicle insurance, but the system instead invented a contradiction with the separate Q2 2025 document and declined to answer. Missing/wrong: The correct answer is 35 from the Q3 2025 document (S2), which the system itself cited. The system wrongly claimed a conflict with the Q2 document (S4), which reports 37 for a different period, and so refused to give the answer.

### 3-rd-qrt-2024-38127b-c2-hy — incorrect (generation)

- Document: 3-rd qrt 2024.pdf; evidence rank (hybrid): 5; source document rank: 3
- Question: Քանի՞ հայց են ֆիզիկական անձինք ներկայացրել ապահովագրական կազմակերպությունների դեմ 2024 թվականի 3-րդ եռամսյակում՞
- Answer: 2024 թվականի 3-րդ եռամսյակում (հուլիս-սեպտեմբեր) ֆինանսական համակարգի միջնորդի գրասենյակը ստացել է 1,408 հայց։ Սակայն աղբյուրները չեն նշում այդ ընթացքում ապահովագրական կազմակերպությունների դեմ ներկայացված հայցերի ճշգրիտ թիվը, քանի որ S3 փաստաթուղթը ընդհանուր վիճակագրություն է տալիս առանց հատուկ բաժանման։ Համեմատության համար՝ հունիս ամսվա տվյալներով (S7) ապահովագրական կազմակերպությունների դեմ ֆիզիկական անձանց կողմից ներկայացվել է 488 հայց, իսկ հուլիսի տվյալներով (S8)՝ 395 հայց։ Այսպիսով, 3-րդ եռամսյակի ամբողջական թիվը ապահովագրական հայցերի համար ուղղակիորեն փաստաթղթերում չի նշված, թեև հայցերի ը
- Judge: The cited passage explicitly lists 'Against insurance organisations ... Natural person: 1237', so the system's claim that the number is absent is wrong, though its cited figures for other months and the 1,408 total are accurately drawn from the excerpts. Missing/wrong: The system failed to find the key figure 1237, which is stated in the Q3 2024 passage as the number of claims by natural persons against insurance organisations; it instead claimed the figure is not in the sources.

### 3-rd-qrt-2024-38127b-c2-en — incorrect (generation)

- Document: 3-rd qrt 2024.pdf; evidence rank (hybrid): 8; source document rank: 2
- Question: How many claims did natural persons file against insurance organisations in the 3rd quarter of 2024?
- Answer: 2024 թվականի 3-րդ եռամսյակում (հուլիս-սեպտեմբեր) բնակչությունը դիմել է 1,408 հայցով։ Սակայն տրամադրված փաստաթղթերում չկա այդ հայցների մանրամասն վերլուծությունը գործունեության ոլորտի (օրինակ՝ ապահովագրական կազմակերպություններ) համար։ Միայն S5 աղբյուրում նշված են ապահովագրական կազմակերպությունների դեմ բնակչության կողմից ներկայացված 1,372 հայց, սակայն դա վերաբերում է տարեվերջին կամ այլ ժամանակահատվածի, ոչ թե կոնկրետ 3-րդ եռամսյակին։ Այսպիսով, 3-րդ եռամսյակի համար կոնկրետ թիվը, որը վերաբերում է միայն ապահովագրական կազմակերպությունների դեմ ներկայացված հայցերին, փաստաթղթերում բացակայում է։
- Judge: The system claims the Q3 insurance figure is missing and uses the Q4 document's 1372 figure, while the cited Q3 source passage actually lists 1237 natural-person claims against insurance organisations. The answer is therefore wrong and its claims about the source are not supported by the cited excerpts. Missing/wrong: The correct answer is 1237 claims by natural persons against insurance organisations in Q3 2024, found in the 3-rd qrt 2024 passage (S2 was cited but its insurance figure was not used). The system instead cited the 4th quarter document (S5) with 1372 and wrongly claimed the Q3 figure is absent.

### 3-rd-qrt-2022-b6f7f2-c4-hy — incorrect (retrieval)

- Document: 3-rd-qrt-2022.pdf; evidence rank (hybrid): –; source document rank: –
- Question: 2022 թվականի հուլիս-սեպտեմբեր ամիսներին Ֆինանսական համակարգի միջնորդը քանի AMD փոխհատուցում է ապահովել հաճախորդներին հայցերի գծով:
- Answer: 2022 թվականի հուլիս ամսին Ֆինանսական համակարգի միջնորդը հաճախորդներին փոխհատուցել է 22,487,067 AMD: 2022 թվականի սեպտեմբեր ամսին փոխհատուցումը կազմել է 24,848,812 AMD: Այս երկու ամիսների ընթացքում ընդհանուր փոխհատուցումը կազմել է 47,335,879 AMD (22,487,067 + 24,848,812):
- Judge: The system's figures for July and September are supported by its cited excerpts, but it answered a narrower period and missed the quarterly total of 70,577,545 AMD stated in the Q3 source passage. Missing/wrong: The question asks for the total compensation for July-September 2022, which is 70,577,545 AMD per the Q3 passage. The system instead summed only July (22,487,067 AMD) and September (24,848,812 AMD), omitting August and giving 47,335,879 AMD as the total.

### 3-rd-qrt-2022-b6f7f2-c4-en — false_abstention (retrieval)

- Document: 3-rd-qrt-2022.pdf; evidence rank (hybrid): –; source document rank: –
- Question: How much compensation in AMD did the Financial System Mediator secure for customers from July to September 2022 after settling claims?
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### 4-nd-qrt-2025-e95c76-c2-en — false_abstention (generation)

- Document: 4-nd qrt 2025.pdf; evidence rank (hybrid): 6; source document rank: 6
- Question: In Q4 2025, how many claims from natural persons concerning vehicle insurance were received by the Financial System Mediator's Office?
- Answer: Տրված փաստաթղթերում չկա տեղեկություն 2025 թվականի 4-րդ եռամսյակի (հոկտեմբեր-դեկտեմբեր) վերաբերյալ։

### 4-rd-qrt-2024-4e24d4-c3-en — incorrect (retrieval)

- Document: 4-rd qrt 2024.pdf; evidence rank (hybrid): 14; source document rank: 14
- Question: According to the Financial System Mediator's Q4 2024 statistics, how many claims did natural persons submit against insurance organisations under CMTPLI (including Bureau)?
- Answer: Օգտատիրոջ հարցում նշված 4-րդ եռամսյակի (Q4) վերլուծությունը չի պարունակվում տրված փաստաթղթերում, քանի որ առկա են միայն առանձին ամիսների կամ այլ եռամսյակների տվյալներ։ Սակայն, 2024 թվականի դեկտեմբերի վերջնագրում (S2) նշված է, որ բնական անձանց կողմից սուբմիտված CMTPLI (ներառյալ Bureau) ապահովագրության պահանջները գումարելով կազմել են 493: Հետևաբար, Q4 2024-ի ընդհանուր թիվը կարելի է հաշվարկել՝ գումարելով 2024 թվականի հոկտեմբերի, նոյեմբերի և դեկտեմբերի տվյալները, սակայն հոկտեմբերի և նոյեմբերի ամսվա համապատասխան տվյալները տրված փաստաթղթերում բացակայում են։ Տրված փաստաթղթերի հիման վրա հնարավոր չէ տրա
- Judge: The correct answer 1306 is directly stated in the cited S3 excerpt from the Q4 2024 document, but the system wrongly said Q4 data was absent and instead presented December's monthly figure of 493 as relevant. Missing/wrong: The system claimed the Q4 2024 figure cannot be found, but the cited 4-rd qrt 2024.pdf excerpt (S3) explicitly states CMTPLI (including Bureau) natural person claims = 1306. The system also cited the December file, which is not the Q4 document, and gave 493 as a Q4 figure.

### 6-2-afe19c-c1-en — incorrect (retrieval)

- Document: 6 (2).pdf; evidence rank (hybrid): –; source document rank: –
- Question: How is the review process at the Mediator described: is it simple and short, or complicated and lengthy?
- Answer: Միջնորդի գրասենյակում գործընթացը նախատեսում է անձնական մոտեցում և չափազանց հասանելի է սպառողների համար, քանի որ պաշտոնական կարգավորված գործընթացների բացակայությունը թույլ է տալիս լայն շրջանակի սպառողների հետ աշխատել։ Գործընթացը սկսվում է բանակցություններով՝ կողմերի միջև համաձայնության գտնելու և հարաբերությունները պահպանելու նպատակով, սակայն եթե բանակցությունները չեն հաջողվում, միջնորդը կայացնում է հիմնավորված որոշում՝ հիմնվելով ՀՀ օրենսդրության, դատական պրակտիկայի և սովորական բիզնես պրակտիկայի վրա։ Միջնորդը կողմերին առաջարկում է ներկայացնել գրավոր բացատրություններ, բացահայտումներ և ապացույցներ
- Judge: The system contradicts the passage's clear statement that the process is simple and short, and its cited excerpts (annual reports and June 2021 statistics) do not support the claim that the process is lengthy or complicated from the consumer's perspective. Missing/wrong: The source passage explicitly says the review process at the Mediator (Հաշտարար) is simple and short, without wrangling (պարզ է և կարճ՝ առանց քաշքշուկների). The system answer instead describes it as complicated and lengthy, with negotiations, extensions of 14 working days and high caseload, and never mentions the simple/short characterization. The claims about personal approach and high workload are drawn from other documents, not the cited passage on the Mediator's review process.

### 6-2-afe19c-c5-hy — partially_correct (generation)

- Document: 6 (2).pdf; evidence rank (hybrid): 2; source document rank: 1
- Question: Որ կայքից կարելի է լրացուցիչ տեղեկատվություն ստանալ Հաշտարարի գրասենյակի մասին՝ ըստ այս բուկլետի։
- Answer: Հաշտարարի գրասենյակի մասին լրացուցիչ տեղեկատվություն կարելի է ստանալ Հաշտարարի գրասենյակի կայքից՝ www.fsm.am: Բացի այդ, տեղեկատվություն կարելի է ստանալ ՀՀ կենտրոնական բանկի կողմից ստեղծված «Ֆինանսներ բոլորի համար» www.abcfinance.am կայքից: Նաև տեղեկատվություն տարածվում է սոցիալական ցանցերի միջոցով՝ «Facebook» և «YouTube» հարթակներում:
- Judge: The main answer www.fsm.am is correct and supported by the brochure, but the third point cites an annual report about social media dissemination, which goes beyond the question and the cited brochure excerpts. Missing/wrong: The system adds that information is disseminated via Facebook and YouTube, which is from a different document (Annual Report 2022) and not about where to get information in this brochure; the question asks only which website, and the core answer www.fsm.am is correct. The system also calls abcfinance.am a central bank site as an additional source, which is supported by the passage.

### 6-2-afe19c-c5-en — incorrect (retrieval)

- Document: 6 (2).pdf; evidence rank (hybrid): –; source document rank: –
- Question: Which website can be used to get additional information about the Mediator's office, according to this brochure?
- Answer: Միջնորդի գրասենյակի մասին լրացուցիչ տեղեկությունները կարելի է ստանալ նրա պաշտոնական կայքից, որը զարգացվել է 2022 թվականին և ներկայացնում է դիմելու քայլերը և անհրաժեշտ փաստաթղթերը։ Կայքում տեղադրվում են գրասենյակի գործունեության նորություններ, ֆինանսական գրագիտության նյութեր, դիմումների տիպիկ օրինակներ և բիզնեսի գործարքային սովորույթներ։ Տեղեկատվությունը տարածվում է նաև «Facebook» և «YouTube» սոցիալական ցանցերի միջոցով, որտեղ հրապարակվում են հաշվետվություններ և տեսանյութեր։ Գրասենյակի գործունեությունը հասանելի է հանրությանը նաև զանգվածային մամուլում հրապարակվող հաշվետվությունների միջոցով։
- Judge: The brochure explicitly states the Mediator's office website is www.fsm.am, but the answer never gives this address and relies on annual report excerpts, some of whose claims (e.g., the 2022 launch) are only loosely related to the question. Missing/wrong: The system does not name the website www.fsm.am, which is the key fact from the brochure passage. It cites the Annual Report excerpts instead of the brochure, and adds unsupported claims such as the site being developed in 2022 and describing 'business circulation habits' without the brochure's specific URL.

### 98257ec-commission-recommendation-of-30-da5634-c13-en — partially_correct (generation)

- Document: 98257ec_ commission recommendation of 30 march 1998-l_11519980417en00310034.pdf; evidence rank (hybrid): 5; source document rank: 1
- Question: What guarantees does the 30 March 1998 Commission Recommendation provide to ensure the effectiveness of the consumer dispute procedure?
- Answer: Արդյունավետության ապահովման համար խորհուրդը նախատեսում է, որ սպառողը պետք է ունենա մուտք դեպի գործընթաց՝ առանց օրինական ներկայացուցչի օգտագործման պարտադրվելու։ Գործընթացը պետք է լինի վճարովի չէ կամ ունենա միջին ծախսեր, ինչպես նաև որոշումների կայացման և գործի ուղարկման միջև պետք է անցնի միայն կարճ ժամանակահատված։ Պատասխանատու մարմինը պետք է ունենա ակտիվ դեր՝ հնարավորություն տալով հաշվի առնել բոլոր այն գործոնները, որոնք նպաստում են վեճի լուծմանը։ Գործընթացի և մարմինների գործունեության թափանցիկությունը պետք է երաշխավորվի՝ համոզվելու համար, որ համապատասխանող անձինք ստանում են անհրաժեշտ տեղեկատվութ
- Judge: The answer correctly captures the four guarantees (no lawyer needed, free or moderate cost, short periods, active competent body) but with garbled wording in the cost point and mislabels the issuer as the Council; it adds transparency and hearing points drawn from recitals rather than the effectiveness provision, so it is only partly faithful to the cited excerpt. Missing/wrong: The answer omits that the procedure must be free or of moderate cost clearly (it says 'վճարովի չէ կամ ունենա միջին ծախսեր' which is garbled, roughly 'not paid or have average costs'), and it adds transparency, and party-rights points (items 4 and 5) that come from recitals S6, not from the effectiveness guarantees listed in the S5 passage. Item 2 also reverses the sense of 'free of charges' into an awkward phrasing. The answer also presents the list as the 'Council' (խորհուրդը) rather than the Commission, a minor misattribution.

### annual-report-2022-8a3b90-c79-en — partially_correct (generation)

- Document: Annual Report 2022.pdf; evidence rank (hybrid): 3; source document rank: 1
- Question: According to the 2022 annual report, what percentage of all complaints filed against insurance companies related to CMTPL (compulsory motor third-party liability insurance)?
- Answer: 2022 թվականին դիմումների քանակի համեմատությամբ, ապահովագրական ընկերությունների դեմ ներկայացված բողոքների մեծ մասը (92.89%-ը) վերաբերում էր պարտադիր ավտոմեքենաների երրորդ կողմի պատասխանատվության ապահովագրությանը (CMTPL): S4 Ընդհանուր առմամբ, 2022 թվականին ապահովագրական ընկերությունների և Հայաստանյան Ավտոմեքենաների Ապահովագրական Բյուրոյի դեմ ներկայացված բոլոր դիմումներից 96.08%-ը վերաբերում էր CMTPL-ին: S2 Սա հաստատվում է նաև այն տվյալներով, որ 2022 թվականին ստուգման ենթարկված դիմումների 10.09%-ը վերաբերում էր ապահովագրական ընկերությունների դեմ ներկայացված դեպքերին, իսկ CMTPL-ի դեպքերը կազմում է
- Judge: The response gives the correct 92.89% figure from the source passage, but muddles it with a different 96.08% base and extra claims, some only loosely supported by the cited excerpts. Missing/wrong: The key answer 92.89% is correctly stated in claim [1], but the response adds a 96.08% figure (from S2) framed as 'of all complaints against insurance companies and AMIB', which is a different base (claims investigated, including AMIB and not only complaints), and the answer leads with a mix of bases; the 96.08% claim is supported by S2 but conflates the question's framing. Claim [3] also ties the 10.09% figure to CMTPL dominance, which is only loosely supported by S4 (which says CMTPL was largest share, not specifically in the investigated-claims group). Claim [4] figures (2,738 and 1,553) are from S5 but are investigated claims, not complaints by the same measure.

### april-2021-d9b185-c0-en — partially_correct (generation)

- Document: April 2021.pdf; evidence rank (hybrid): 6; source document rank: 6
- Question: According to the Financial System Mediator's April 2021 summary, how many complaints were deemed inadmissible for review by the Mediator because they did not meet the law's requirements?
- Answer: 2021 թվականի ապրիլին Բանկային համակարգի միջնորդի գրասենյակը ստացել է 1,334 բողոք, որոնցից 1,283-ը վերաբերում էր ֆինանսական կազմակերպություններին։ ՀՀ «Բանկային համակարգի միջնորդ» օրենքի համաձայն՝ այդ 1,283 բողոքներից 107-ը համարվեց անհնարավոր վերլուծելու (inadmissible)՝ պատճառով, որ դրանք չէին բավարարում օրենքով նշված պահանջներին։ Անհնարավոր համարվող բողոքների թիվը կարող էր լինել տարբեր՝ կախված դատական կամ սուրբիտրագե իրավունքի գործերի առկայության, ներկայացման ժամկետների խախտման կամ օրգանի լիցենզիայի հանձնաժողովի կողմից չեղարկման։
- Judge: The core figure 107 is correct and matches the passage, but the answer misidentifies the mediator as the Banking System Mediator and contains garbled, partly unsupported wording in the reasons section, reducing faithfulness and language quality. Missing/wrong: The answer gives the correct number 107 but wrongly names the body as 'Բանկային համակարգի միջնորդ' (Banking System Mediator) instead of Financial System Mediator; it also misnames the law and includes garbled Armenian ('սուրբիտրագե', 'օրգանի լիցենզիայի հանձնաժողովի կողմից չեղարկման') and an unsupported claim about the reasons varying, which is not in the passage as a hedge.

### april-2021-d9b185-c1-hy — incorrect (generation)

- Document: April 2021.pdf; evidence rank (hybrid): 6; source document rank: 6
- Question: 2021 թվականի ապրիլին ապահովագրական ընկերությունների դեմ ներկայացված պահանջներից քանիսն էին վերաբերում ՄՏՊԼԻ ապահովագրությանը՝ ըստ Ֆինանսական համակարգի միջնորդի ամփոփագրի?
- Answer: 2021 թվականի ապրիլին Ֆինանսական համակարգի միջնորդի կողմից դիտարկված և գրավոր տեսքով ներկայացված պահանջներից 577-ը վերաբերում էին ապահովագրական ընկերություններին, որոնցից ՄՏՊԻ (ներառյալ Արմենիայի Մեքենայական Ապահովագրական Վարչություն) հետ կապված պահանջների թիվը հաստատված չէ այս ամփոփագրում։ Սակայն, եթե դիտարկենք 2021 թվականի ամբողջ տարվա տվյալները՝ ըստ «Արտահայտված պահանջների տեսակները» աղյուսակի, ապահովագրական ընկերությունների դեմ ներկայացված ՄՏՊԻ-ին վերաբերող պահանջների ընդհանուր թիվը կազմել է 4933-ը (2022 թվականի տվյալներով), իսկ 2021 թվականին՝ 3993-ը։ Հատուկ ապրիլի ամսվա համար տրված են միայ
- Judge: The April 2021 passage explicitly lists MTPLI with 387 claims, which the system missed, instead saying the figure was unavailable and citing unrelated annual and other-month data. The Armenian is fluent, and the cited excerpts do support the claims made about those other figures, but the central answer is wrong. Missing/wrong: The answer fails to report the key figure from the April 2021 summary: 387 claims concerned MTPLI (MTPLI | 387 in the claims-against-insurance-companies breakdown). Instead it claims the MTPLI count is not stated, and offers 577 (total written claims), 4933/3993 (annual figures from a different report), and 302-328 (other months).

### april-2021-d9b185-c1-en — incorrect (generation)

- Document: April 2021.pdf; evidence rank (hybrid): 4; source document rank: 4
- Question: According to the Financial System Mediator's April 2021 summary, how many claims against insurance companies concerned MTPLI?
- Answer: Մարտի 2021 թվականի փաստաթղթում նշված է, որ դեպքերը վերաբերում էին MTPLI-ին (ներառյալ բյուրոն)՝ 409 հատակետով։ Ապրիլի 2021 թվականի ամփոփագրում կանխատեսված տվյալները չեն ներկայացված, սակայն մարտի տվյալների հիման վրա կարելի է ենթադրել, որ այդ ժամանակահատվածում MTPLI-ին վերաբերող դեպքերի թիվը կազմել է 409։ Մայիսի 2021 թվականի փաստաթղթում նշված է, որ MTPLI-ին (ներառյալ բյուրոն) վերաբերող դեպքերի թիվը կազմել է 328։ Հունիսի 2021 թվականի փաստաթղթում MTPLI-ին (ներառյալ բյուրոն) վերաբերող դեպքերի թիվը կազմել է 302։ Օգոստոսի 2021 թվականի փաստաթղթում MTPLI-ին (ներառյալ բյուրոն) վերաբերող դեպքերի թիվը կազմ
- Judge: The April 2021 source clearly lists MTPLI (387), but the system says April data is not presented and substitutes March's 409, which is unsupported for April; the May/June/August figures are off-question and the system misstates April's content. Missing/wrong: The April 2021 passage states MTPLI claims were 387; the system answer instead attributes 409 to March 2021 and gives figures for May, June and August, failing to report the April figure and wrongly claiming April data is absent.

### april-2022-565ae2-c4-hy — partially_correct (generation)

- Document: April 2022.pdf; evidence rank (hybrid): 1; source document rank: 1
- Question: Ապրիլ 2022-ին Ֆինանսական համակարգի միջնորդի կողմից քննված և կարգավորված հայտարարությունների քանակը որքա՞ն էր, և հաճախորդներին որքան գումար է փոխհատուցվել:
- Answer: 2022 թվականի ապրիլին Բանկային համակարգի միջնորդը քննել և կարգավորել է 496 հայտարարություն: Այս գործունեության արդյունքում հաճախորդներին վճարվել է 29,137,704 դրամ:
- Judge: Both key numbers match the source passage and are supported by the cited excerpt, but the answer misidentifies the institution as the banking system mediator, which is a material naming error. The Armenian is understandable but contains a term error and uses 'դրամ' for AMD, which is acceptable. Missing/wrong: The system names the body as 'Բանկային համակարգի միջնորդը' (Banking system mediator) instead of the Financial System Mediator (Ֆինանսական համակարգի միջնորդ); the figures 496 and 29,137,704 are correct.

### april-2022-565ae2-c4-en — incorrect (generation)

- Document: April 2022.pdf; evidence rank (hybrid): 10; source document rank: 10
- Question: In April 2022, how many claim statements did the Financial System Mediator review and settle, and how much money was compensated to customers?
- Answer: 2022 թվականի ապրիլին Բանկային համակարգի միջնորդը դիտարկեց և կարգավորեց 421 բողոքարկման նախագիծ (claim statement): Այդ ընթացքում հաճախորդներին վճարվեց 33,878,249 դրամ: Նշենք, որ S3 փաստաթղթում նշված է, որ 421 բողոքարկում ներկայացվել է ապրիլին, իսկ մայիսի տվյալներում նույնպես նշված են 547 կարգավորված դեպք, սակայն հարցը վերաբերում է միայն ապրիլին:
- Judge: The system cited the May 2022 document and reported April figures that do not match the April source, which states 496 settled claims and 29,137,704 AMD compensation. The cited excerpt's 421 figure refers to claims submitted, not claims reviewed and settled, and the 33,878,249 figure does not appear in the cited excerpts at all. Missing/wrong: The answer gives 421 claims and 33,878,249 AMD, citing the May 2022 document; the April 2022 passage states 496 claim statements reviewed and settled and 29,137,704 AMD compensated. The answer used the wrong source and wrong numbers, and its figures (421, 33,878,249) are not in the April passage.

### april-2023-941a13-c2-hy — incorrect (retrieval)

- Document: April 2023.pdf; evidence rank (hybrid): –; source document rank: 15
- Question: Ֆինանսական համակարգի միջնորդի գրասենյակում 2023 թվականի ապրիլին քննված պահանջների արդյունքում ընդամենը ինչքա՞ն գումար փոխհատուցվեց հաճախորդներին:
- Answer: 2023 թվականի ապրիլին ֆինանսական համակարգի միջնորդի գրասենյակում քննվել և կարգավորվել է 1,532 պահանջ։ Այդ ընթացքում հաճախորդներին վճարվել է 81,609,273 դրամ։
- Judge: The system cited a different document (2nd quarter 2023, April to June) and gave its totals, which do not match the April 2023 passage's 480 claims and 27,703,853 AMD compensation. Missing/wrong: The system answered with 1,532 claims and 81,609,273 AMD from the Q2 2023 (April to June) report, but the question asks about April 2023 and the correct figures are 480 claim statements and 27,703,853 AMD from the April 2023 document.

### april-2023-941a13-c2-en — incorrect (retrieval)

- Document: April 2023.pdf; evidence rank (hybrid): –; source document rank: 2
- Question: In April 2023, how much money in total was compensated to customers as a result of the claims reviewed and settled by the Financial System Mediator's office?
- Answer: 2023 թվականի ապրիլ-հունիս քառորդում (ինչը ներառում է ապրիլ ամիսը) ֆինանսական համակարգի միջնորդի գրասենյակը դատարկեց և կարգավորեց 1,532 պահանջ, որի արդյունքում հաճախորդներին վճարվեց 81,609,273 դրամ։
- Judge: The question asks specifically about April 2023, and the correct source states 480 claims and 27,703,853 AMD for April; the system used the quarterly total from a different document, so the key figures are wrong. The Armenian is fluent, and the cited excerpt does support its numbers, but those numbers answer a different period. Missing/wrong: The system answered with the Q2 (April-June) figures of 1,532 claims and 81,609,273 AMD from a different document (2nd qrt 2023.pdf), instead of the April 2023 figures of 480 claim statements and 27,703,853 AMD stated in the April 2023 passage.

