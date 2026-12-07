# Q&A accuracy report

- Dataset: `qa_fsm_laws_v1.jsonl` (488 items: 482 answerable, 6 out-of-scope)
- Generator: `qwen/qwen3.5-9b`; judge: `anthropic/claude-haiku-5.5`; time: 2026-12-06T11:17:03+00:00
- Estimated cost (USD): 0.338

## Headline

| Metric | Value |
|---|---|
| accuracy | 0.476 |
| strict_accuracy | 0.357 |
| answered_rate | 0.770 |
| false_abstention_rate | 0.230 |
| correct_abstention_rate | 1.000 |
| faithful_rate | 0.437 |
| cites_source_document_rate | 0.860 |
| cites_evidence_rate | 0.774 |
| numeric_facts_rate | 0.708 |
| armenian_answer_rate | 1.000 |
| judge_language_good_rate | 0.666 |
| repair_rate | 0.003 |
| infrastructure_errors | 0 |

`accuracy` counts correct = 1, partially correct = 0.5, wrong or abstained = 0 over answerable items.

## Outcomes and failure stage

| Outcome | Count |
|---|---|
| correct | 172 |
| correct_abstention | 6 |
| false_abstention | 111 |
| incorrect | 84 |
| partially_correct | 115 |

Failure stage: `retrieval` = the evidence chunk was not in the hybrid top 10; `generation` = it was retrieved but the answer was wrong or abstained.

| Stage | Count |
|---|---|
| retrieval | 137 |
| generation | 173 |

## Retrieval (rank of the first chunk containing the expected evidence)

| Variant | target | R@1 | R@5 | R@10 | R@20 | MRR |
|---|---|---|---|---|---|---|
| dense | evidence | 0.446 | 0.672 | 0.772 | 0.859 | 0.551 |
| dense | document | 0.585 | 0.770 | 0.855 | 0.919 | 0.670 |
| lexical | evidence | 0.118 | 0.189 | 0.205 | 0.239 | 0.149 |
| lexical | document | 0.178 | 0.307 | 0.413 | 0.541 | 0.246 |
| hybrid | evidence | 0.224 | 0.575 | 0.697 | 0.788 | 0.382 |
| hybrid | document | 0.355 | 0.710 | 0.822 | 0.894 | 0.517 |

Latency per answer (s): p50 5.750, p95 9.990, max 19.000. Mean generator prompt: 4001 tokens.

## Breakdown

| language | n | accuracy | strict_accuracy | answered_rate | faithful_rate | hybrid_evidence_recall@10 |
|---|---|---|---|---|---|---|
| en | 241 | 0.456 | 0.311 | 0.751 | 0.381 | 0.710 |
| hy | 247 | 0.496 | 0.402 | 0.788 | 0.489 | 0.685 |

| category | n | accuracy | strict_accuracy | answered_rate | faithful_rate | hybrid_evidence_recall@10 |
|---|---|---|---|---|---|---|
| abstention | 6 | – | – | – | – | – |
| date | 22 | 0.682 | 0.591 | 0.818 | 0.389 | 0.909 |
| definition | 12 | 0.500 | 0.250 | 0.917 | 0.182 | 0.917 |
| entity | 10 | 0.600 | 0.500 | 0.900 | 0.556 | 0.600 |
| fact | 50 | 0.540 | 0.300 | 0.860 | 0.372 | 0.900 |
| number | 338 | 0.428 | 0.343 | 0.725 | 0.473 | 0.627 |
| procedure | 50 | 0.620 | 0.400 | 0.900 | 0.356 | 0.840 |

| knowledge base | n | accuracy | strict_accuracy | answered_rate | faithful_rate | hybrid_evidence_recall@10 |
|---|---|---|---|---|---|---|
| FSM-docs | 478 | 0.473 | 0.354 | 0.768 | 0.436 | 0.695 |
| FSM-docs, Օրենքներ | 6 | – | – | – | – | – |
| Օրենքներ | 4 | 0.875 | 0.750 | 1.000 | 0.500 | 1.000 |

## Weakest documents (lowest accuracy first)

| document | n | accuracy | strict_accuracy | answered_rate | faithful_rate | hybrid_evidence_recall@10 |
|---|---|---|---|---|---|---|
| 1-st qrt 2024.pdf | 2 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| 1-st qrt 2025.pdf | 2 | 0.000 | 0.000 | 0.500 | 0.000 | 0.000 |
| 2-nd qrt 2025.pdf | 2 | 0.000 | 0.000 | 1.000 | 0.000 | 0.000 |
| 2nd qrt 2023.pdf | 2 | 0.000 | 0.000 | 0.500 | 0.000 | 0.000 |
| 3-nd qrt 2025.pdf | 2 | 0.000 | 0.000 | 0.500 | 0.000 | 0.500 |
| 3rd qrt 2023.pdf | 2 | 0.000 | 0.000 | 1.000 | 0.000 | 0.000 |
| 4th qrt 2022.pdf | 2 | 0.000 | 0.000 | 0.000 | – | 1.000 |
| April 2023.pdf | 2 | 0.000 | 0.000 | 1.000 | 1.000 | 0.000 |
| April 2024.pdf | 2 | 0.000 | 0.000 | 0.500 | 1.000 | 0.000 |
| April 2025.pdf | 2 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| April 2026.pdf | 2 | 0.000 | 0.000 | 1.000 | 0.000 | 0.000 |
| August 2022.pdf | 4 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| August 2023.pdf | 2 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| August 2024.pdf | 2 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| August 2025.pdf | 2 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| August 2026.pdf | 2 | 0.000 | 0.000 | 0.500 | 0.000 | 0.000 |
| December 2022.pdf | 2 | 0.000 | 0.000 | 0.500 | 1.000 | 0.000 |
| December 2024.pdf | 2 | 0.000 | 0.000 | 1.000 | 0.500 | 0.000 |
| December 2025.pdf | 2 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| February 2023.pdf | 2 | 0.000 | 0.000 | 0.500 | 0.000 | 0.500 |
| February 2024.pdf | 2 | 0.000 | 0.000 | 0.500 | 0.000 | 0.000 |
| February 2025.pdf | 2 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| January 2025 (1).pdf | 2 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| January 2025.pdf | 2 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| January_2024.pdf | 2 | 0.000 | 0.000 | 0.000 | – | 0.000 |

## Failed or partial items (310; first 40)

### 1-1-ab11ca-c1-en — false_abstention (retrieval)

- Document: 1 (1).pdf; evidence rank (hybrid): 13; source document rank: 13
- Question: Within what time limit must the bank credit funds received into a customer's account, once the payment document reaches the bank, according to the bank account rules?
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### 1-1-ab11ca-c5-en — false_abstention (retrieval)

- Document: 1 (1).pdf; evidence rank (hybrid): 13; source document rank: 4
- Question: How many times of entering a wrong PIN code can cause an ATM to seize a payment card?
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### 1-st-qrt-2024-733f18-c2-hy — false_abstention (retrieval)

- Document: 1-st qrt 2024.pdf; evidence rank (hybrid): –; source document rank: 1
- Question: 2024 թվականի առաջին եռամսյակում ֆիզիկական անձանցից քանի՞ պահանջ է ստացվել փողի փոխանցման կազմակերպությունների դեմ։
- Answer: Փաստաթղթերում նշված են ֆիզիկական անձանց կողմից ներկայացված ընդհանուր պահանջների քանակը, սակայն բացակայում է տեղեկատվությունը այն մասին, որ դրանցից որոշները վերաբերում են փողի փոխանցման կազմակերպությունների դեմ։

### 1-st-qrt-2024-733f18-c2-en — false_abstention (retrieval)

- Document: 1-st qrt 2024.pdf; evidence rank (hybrid): 12; source document rank: 1
- Question: How many claims from natural persons were received against money transfer organisations in the first quarter of 2024?
- Answer: Փաստաթղթերում չկա տվյալներ, որոնք ցույց են տալիս դրամափոխանակման կազմակերպությունների դեմ ներկայացված բողոքների քանակը առաջին եռամսյակի (հունվար-մարտ) ընթացքում։

### 1-st-qrt-2025-2-73820b-c2-en — false_abstention (generation)

- Document: 1-st qrt 2025 (2).pdf; evidence rank (hybrid): 6; source document rank: 6
- Question: In Q1 2025, how many claims from natural persons against insurance organisations concerned CMTPLI (including Bureau) at the Financial System Mediator's Office?
- Answer: Տրված փաստաթղթերում չկան տվյալներ Q1 2025 (մարտ, ապրիլ, մայիս) շրջանի համար։ Առկա են միայն 2024 թվականի 4-րդ եռամսյակի (S8), 2025 թվականի 2-րդ եռամսյակի (S5) և 2025 թվականի առանձին ամիսների (օգոստոս S3, սեպտեմբեր S4) վիճակագրությունը։

### 1-st-qrt-2025-2-73820b-c3-hy — false_abstention (retrieval)

- Document: 1-st qrt 2025 (2).pdf; evidence rank (hybrid): –; source document rank: –
- Question: Ֆինանսական համակարգի միջնորդը 2025 թվականի հունվար-մարտ ամիսներին քանի հայտարարագիր է քննարկել և կարգավորել, և որքան գումար է փոխհատուցվել հաճախորդներին:
- Answer: Փաստաթղթերում բացակայում է 2025 թվականի հունվար-մարտ ամիսների վերաբերյալ տվյալները, որոնք պահանջվում են հարցին պատասխանելու համար։ Առկա են միայն հունվարից ապրիլ (S1), մայիս (S7), սեպտեմբերից դեկտեմբեր (S3, S5) ամիսների կամ եռամսյակների վերլուծություններ, սակայն հենց հունվար-մարտի ընդհանուր ցուցանիշները նշված չեն։ Տրված փաստաթղթերում նշված են ընդամենը ընդունված հայտարարագրերի քանակը (օրինակ՝ 636 ֆիզիկական անձանց համար դեկտեմբերին), բայց ոչ քննարկված կամ կարգավորված գործերի ընդհանուր թիվը այդ ժամանակահատվածում։ Փաստաթղթերում չկա փոխհատուցված գումարների մասին տեղեկատվություն, և նույնիսկ այն ամիսն

### 1-st-qrt-2025-2-73820b-c3-en — partially_correct (generation)

- Document: 1-st qrt 2025 (2).pdf; evidence rank (hybrid): 1; source document rank: 1
- Question: How many claim statements did the Financial System Mediator review and settle in January-March 2025, and how much money was compensated to customers?
- Answer: 2025 թվականի հունվար-մարտ ամիսներին Բանկային համակարգի միջնորդի գրասենյակը դիտարկել և կարգավորել է 1,706 բողոքագրեր։ Այդ ընթացքում հաճախորդներին վճարվեց 102,461,170 դրամ։ Հաշվետվության համաձայն՝ այդ ժամանակահատվածում գրասենյակը ստացել է 4,899 բողոք և 1,774 բողոքագիր։
- Judge: The numbers 1,706 claim statements and 102,461,170 AMD match the passage, so the essential facts are right, but the answer misidentifies the mediator body. The third claim is supported by S2 but is extra detail outside the question. Missing/wrong: The system names the body as 'Բանկային համակարգի միջնորդի գրասենյակը' (Banking system mediator office) instead of the Financial System Mediator (Ֆինանսական համակարգի միջնորդ) that the passage names. The core figures 1,706 claims and 102,461,170 AMD are correct. The third sentence about 4,899 complaints and 1,774 claims is from a different excerpt and is not the answer asked, though it is cited.

### 1-st-qrt-2025-9c7154-c2-hy — incorrect (retrieval)

- Document: 1-st qrt 2025.pdf; evidence rank (hybrid): –; source document rank: 2
- Question: 2025 թվականի 1-ին եռամսյակում ֆիզիկական անձինք քանի՞ հայց են ներկայացրել ապահովագրական կազմակերպությունների դեմ՝ առողջության ապահովագրության հետ կապված՞
- Answer: Ֆինանսական համակարգի միջնորդի գրասենյակը 2025 թվականի հունվարին ստացել է 9 առողջության ապահովագրության հետ կապված հայց, որոնք ներկայացրել են ֆիզիկական անձինք։ Նույն տվյալները հաստատվում են նաև այլ փաստաթղթերում, որտեղ նշված է, որ հունվարին ֆիզիկական անձանց կողմից ներկայացված առողջության ապահովագրության հետ կապված հայցերի քանակը եղել է 10 (S8)։ Հակասություն կա S1 և S8 փաստաթղթերի միջև, քանի որ դրանք նույն ամսվա (հունվար 2025) վերաբերող տվյալներ են, բայց տարբեր քանակներ են նշում (9-ը և 10-ը)։ Այլ ամիսների համար (օրինակ՝ մարտ, ապրիլ, մայիս, սեպտեմբեր, հոկտեմբեր) առողջության ապահովագրության հետ կա
- Judge: The system missed the Q1 2025 health insurance natural-person figure of 35 in the source passage and instead relied on monthly January documents that do not match the question's period, and it invented a contradiction. Its claim that the quarterly figure is unavailable is contradicted by the passage. Missing/wrong: The key fact is 35 natural-person claims for health insurance in Q1 2025 (from the 1-st qrt 2025.pdf passage, 'Health insurance; Natural person: 35'). The system instead cited January figures (9 and 10) from other documents, which are not the quarterly total, and wrongly claimed the quarterly data cannot answer the question.

### 1-st-qrt-2025-9c7154-c2-en — false_abstention (retrieval)

- Document: 1-st qrt 2025.pdf; evidence rank (hybrid): 15; source document rank: 1
- Question: In Q1 2025, how many claims did natural persons file against insurance organisations in connection with health insurance?
- Answer: Փաստաթղթերում չկա տվյալներ, որոնք ցույց կտային բնականոն անձանց կողմից առաջարկված առողջապահական վստահության հետ կապված պահանջների քանակը միայն 2025 թվականի առաջին եռամսյակի (հունվար-մարտ) ընթացքում։

### 1st-quarter-fd51d7-c3-en — partially_correct (generation)

- Document: 1st quarter.pdf; evidence rank (hybrid): 3; source document rank: 3
- Question: How many claims were submitted to the Financial System Mediator from January to March 2022 based on customer complaints about financial services provided by organisations?
- Answer: 2022 թվականի հունվարից մարտ ամիսներին ֆինանսական կազմակերպությունների կողմից առաջարկվող ֆինանսական ծառայությունների վրա հիմնված՝ 1,569 պահանջ ներկայացվեց Բյուրոյին։
- Judge: The figure 1,569 matches the passage and is supported by the cited excerpt, and the Armenian is fluent. However, it wrongly calls the recipient the Bureau instead of the Financial System Mediator. Missing/wrong: The answer names the recipient as 'Բյուրո' (the Bureau) rather than the Financial System Mediator (Ֆինանսական համակարգի միջնորդ), which is a minor misidentification of the body; the number 1,569 is correct.

### 1st-quarter-fd51d7-c4-hy — incorrect (retrieval)

- Document: 1st quarter.pdf; evidence rank (hybrid): 12; source document rank: 12
- Question: Ֆինանսական համակարգի միջնորդի կողմից 2022 թվականի հունվար-մարտ ամիսներին քննված և կարգավորված հայտարարությունների ընդհանուր քանակը որքա՞ն է և հաճախորդներին ինչ գումար է փոխհատուցվել։
- Answer: 2022 թվականի հունվար-մարտ ամիսներին Բանկային համակարգի միջնորդը քննել և կարգավորել է 1,593 հայտարարություն։ Այդ ընթացքում հաճախորդներին վճարվել է 85,281,849 դրամ։
- Judge: Both numbers are wrong and contradict the 1st quarter 2022 passage, which states 1,526 claims and 80,445,421 AMD; the system cited the 2023 document's figures instead.} Missing/wrong: The system gave 1,593 claims and 85,281,849 AMD; the correct figures from the source passage are 1,526 claims and 80,445,421 AMD. It also named the 'Banking System Mediator' instead of the Financial System Mediator, and the cited figures came from a different document (JANUARY-MARCH 2023.pdf) rather than the 2022 document.

### 1st-quarter-fd51d7-c4-en — incorrect (retrieval)

- Document: 1st quarter.pdf; evidence rank (hybrid): –; source document rank: 13
- Question: How many claim statements did the Financial System Mediator review and settle from January to March 2022, and how much money was compensated to customers?
- Answer: 2022 թվականի հունվարին ֆինանսական համակարգի մեկնաբանը դիտարկել և կարգավորել է 388 պահանջ, որի արդյունքում հաճախորդներին վճարվել է 20,308,431 դրամ։ 2022 թվականի մարտին մեկնաբանը դիտարկել և կարգավորել է 654 պահանջ, որի արդյունքում հաճախորդներին վճարվել է 34,077,050 դրամ։ Այսպիսով, 2022 թվականի հունվարից մարտ ամիսներին ընդհանուր առմամբ դիտարկվել և կարգավորվել են 1,042 (388 + 654) պահանջներ։ Այդ ընթացքում հաճախորդներին ընդհանուր առմամբ վճարվել է 54,385,481 (20,308,431 + 34,077,050) դրամ։
- Judge: The passage explicitly gives the January-to-March totals (1,526 claims, 80,445,421 AMD), but the system computed a partial sum from two months and presented it as the answer, which contradicts the source and is not supported by the cited excerpts for the full period. Missing/wrong: The system summed only January (388) and March (654) figures and ignored February; the passage states the Q1 total from January to March was 1,526 claim statements and 80,445,421 AMD compensated. The system's total of 1,042 and 54,385,481 AMD contradicts the passage, and it omitted the February data entirely.

### 2-cv-2025-2-99b9bc-c1-en — partially_correct (generation)

- Document: 2-cv 2025 (2).pdf; evidence rank (hybrid): 1; source document rank: 1
- Question: In the April–June 2026 reporting period, how many claims from natural persons were filed against insurance organisations in connection with CMTPLI (including Bureau)?
- Answer: Մարտից մինչև սեպտեմբեր 2026 թվականը գրանցված բոլոր ամսաթվերի համառոտ վիճակագրությունը ներկայացնող փաստաթղթերում (S2-S8) CMTPLI-ի կապակցությամբ առաջադրված պահանջների մասին տվյալներ բացակայում են։ Միայն «2-cv 2025 (2).pdf» փաստաթուղթը (S1), որը վերաբերում է 2026 թվականի ապրիլ-հունիս ժամանակահատվածին, պարունակում է անհատների կողմից դիմավորված պահանջների մանրամասն վիճակագրությունը։ Այդ փաստաթղթի համաձայն՝ 2026 թվականի ապրիլ-հունիս ժամանակահատվածում անհատները անշարժ գույքի իրավունքների խախտման հետ կապված ապահովագրական կազմակերպությունների դեմ առաջադրել են 1524 պահանջ։ Այդ ընդհանուր թվից 1357 պահանջ
- Judge: The core answer 1357 matches the passage, but the response includes incorrect framing (property-rights attribution, false claim that no data exists in other documents) and some unclear Armenian, so it is only partially correct and partially faithful. Missing/wrong: The final answer 1357 is correct, but the response contains erroneous and confusing statements: it says the 1524 figure relates to property rights infringement claims (the passage says 'Against insurance organisations, in connection with' with 1524 natural-person claims, not specifically property rights), and its opening claim that the documents cover March to September 2026 with no data is inconsistent with the sources, which do contain monthly claim data. It also misattributes the report period, and the phrase 'Միայն ... անհատների կողմից դիմավորված' is garbled.

### 2-nd-qrt-2022-e2f893-c4-hy — false_abstention (retrieval)

- Document: 2-nd qrt 2022.pdf; evidence rank (hybrid): –; source document rank: –
- Question: Ֆինանսական համակարգի միջնորդի գնահատմամբ 2022 թվականի ապրիլից հունիս ընկած ժամանակահատվածում քանի՞ հայտարարագիր է քննվել և որքա՞ն գումար է հատուցվել սպառողներին։
- Answer: Տրված փաստաթղթերում բացակայում է 2022 թվականի ապրիլ-հունիս ընկած ժամանակահատվածին վերաբերող կոնկրետ տվյալները գնահատման հայտարարագրերի քանակի և սպառողներին հատուցված գումարի մասին։

### 2-nd-qrt-2022-e2f893-c4-en — false_abstention (retrieval)

- Document: 2-nd qrt 2022.pdf; evidence rank (hybrid): –; source document rank: –
- Question: According to the Financial System Mediator's report for April to June 2022, how many claim statements were reviewed and settled, and how much money was compensated to customers?
- Answer: Տրված փաստաթղթերում չկա «2022 թվականի ապրիլ-հունիս» ժամանակահատվածին վերաբերող հաշվետվություն, որտեղ նշված կլինեն դիմումների քանակը և տոգորված գումարները։

### 2-nd-qrt-2024-78f188-c2-en — incorrect (generation)

- Document: 2-nd qrt 2024.pdf; evidence rank (hybrid): 8; source document rank: 8
- Question: How many claims did the Office of the Financial System Mediator receive from natural persons in Q2 2024 against insurance organisations concerning CMTPLI (including the Bureau)?
- Answer: 2024 թվականի երկրորդ քառորդում (մայիս-հուլիս) բնակչությունից ստացված և ապահովագրական կազմակերպությունների դեմ ներկայացված CMTPLI (ներառյալ գրասենյակը) վերաբերյալ պահանջների թիվը կազմել է 1306:
- Judge: The system cited the 4th quarter 2024 report instead of the 2nd quarter report, giving 1306 instead of the correct 1,263, so the key fact is wrong and not supported by the Q2 source. Missing/wrong: The correct figure is 1,263 (from the Q2 2024 document '2-nd qrt 2024.pdf'); the system answered 1306, which is the Q4 2024 figure from a different document ('4-rd qrt 2024.pdf'). The system also wrongly labelled the period as May-July and cited the wrong quarter.

### 2-nd-qrt-2025-1a3378-c2-hy — incorrect (retrieval)

- Document: 2-nd qrt 2025.pdf; evidence rank (hybrid): 16; source document rank: –
- Question: 2025 թվականի հուլիս-սեպտեմբեր ժամանակահատվածում Ֆինանսական համակարգի միջնորդի գրասենյակը քանի՞ պահանջի հայտարարություն է քննել և կարգավորել:
- Answer: 2025 թվականի հուլիս-սեպտեմբեր քառորդում գրասենյակը ստացել է 1,848 պահանջ, որոնցից 1,539-ը կարգավորվել (հայտարարություն) է։
- Judge: The cited excerpts are from the Q4 2025 and Q3 2025 reports, and the 1,848 figure belongs to October-December, not July-September; the passage clearly states 1,691 settled claim statements for July-September, so the answer is wrong and unsupported by the correct period's data. Missing/wrong: The correct answer is 1,691 claim statements reviewed and settled in July-September 2025; the system instead gave 1,848 claims (which is the October-December 2025 figure from S3) and 1,539 accepted claims (from a different excerpt, 3-nd qrt), and it mixed up the reporting periods.

### 2-nd-qrt-2025-1a3378-c2-en — incorrect (retrieval)

- Document: 2-nd qrt 2025.pdf; evidence rank (hybrid): 12; source document rank: –
- Question: How many claim statements did the Financial System Mediator review and settle in July-September 2025?
- Answer: 2025 թվականի հուլիս-սեպտեմբեր ամիսներին Բանկային համակարգի միջնորդը դիտարկել և կարգավորել է 1,601 բողոքի նախագծեր։ Նույն ժամանակահատվածում (հուլիս-սեպտեմբեր) տրամադրված են նաև այլ տվյալներ, որոնց համաձայն կարգավորվել է 1,691 բողոքի նախագծեր։ Աղբյուրների միջև գոյություն ունի հակասություն՝ S1-ը նշում է 1,601, իսկ S2-ը՝ 1,691 բողոքի նախագծերի քանակ։ Հուլիս-սեպտեմբեր 2024 թվականի տվյալներով կարգավորվել է 1,500 բողոքի նախագծեր, իսկ 2022 թվականի համապատասխան ժամանակահատվածում՝ 1,310։ Նշված փաստաթղթերում հուլիս-սեպտեմբեր 2025 թվականի վերաբերյալ միայն երկու տարբեր տվյալներ են նշված, որոնցից մեկը կարող
- Judge: The system's headline answer (1,601) is wrong and contradicts the source passage (1,691), and it manufactures a source conflict using a mismatched document, so the answer is not faithful to the cited excerpts for the key claim. Missing/wrong: The system answered 1,601 in its first claim (citing S1, a 3rd quarter 2025 document), which contradicts the cited source passage stating 1,691; it also incorrectly calls the claims 'բողոքի նախագծեր' and cites 2024 and 2022 figures that are not part of the question. The correct figure is 1,691 claim statements, which the system only mentions as a conflicting value.

### 2009-claim-involves-changing-currency-of-7efc84-c0-hy — partially_correct (generation)

- Document: 2009 Claim involves changing currency of a deposit.pdf; evidence rank (hybrid): 2; source document rank: 2
- Question: Դրամական ավանդը դոլարային ավանդի փոխարկելու մերժման դեպքում, ի՞նչ գումարի փոխհատուցում էր հաճախորդը պահանջում բանկից փոխարժեքի տատանումների հետևանքով առաջացած վնասի համար:
- Answer: Հաճախորդը պահանջում էր 63,000 դրամի փոխհատուցում, որը առաջացել էր փոխարժեքի տատանումների հետևանքով։ Սա կապված էր դրամային ավանդը դոլարի վերածելու բանկի կողմից մերժման հետ, երբ հաճախորդը չէր կարողանում գնել դոլար այլ վաճառակետերում։ Բանկը հաստատեց, որ պայմանագրում նախատեսված չէր դրամական ավանդի արժութային փոխարկումը առանց պայմանագրի անվավեր դարձնելու։
- Judge: The core figure 63,000 AMD is correct and the answer is in fluent Armenian, but the second sentence misstates the reason (exchange offices limiting sales to $100 is recast as general inability to buy dollars elsewhere) and the citation for the bank's position is partly unsupported by the excerpts. Missing/wrong: The answer states the 63,000 AMD figure correctly but omits that it was a loss caused by exchange rate fluctuations as the main point is only partly captured; it also adds claims not in the cited excerpts: that the client could not buy dollars at other exchange outlets (the passage says exchange offices rejected selling more than $100), and cites S4 for a claim that the bank 'confirmed' the contract lacked currency conversion without cancelling the contract, which S4 does support in substance, but the first sentence about the bank declining conversion is only loosely reflected.

### 2009-claim-involves-changing-currency-of-7efc84-c2-hy — false_abstention (retrieval)

- Document: 2009 Claim involves changing currency of a deposit.pdf; evidence rank (hybrid): –; source document rank: –
- Question: Ինչ հոդվածի հիման վրա միջնորդը որոշեց, որ բանկը պետք է փոխհատուցի հաճախորդին այն վնասը, որ առաջացել է պայմանագիր կնքելուց անհիմն հրաժարվելու պատճառով, և ինչով ավարտվեց գործը՞
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### 2009-claim-involves-changing-currency-of-7efc84-c2-en — false_abstention (retrieval)

- Document: 2009 Claim involves changing currency of a deposit.pdf; evidence rank (hybrid): –; source document rank: –
- Question: On which article did the mediator conclude that the bank must compensate the client for the loss caused by unjustified refusal to conclude a contract, and how did the case end?
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### 2nd-qrt-2023-f1ff9f-c2-hy — incorrect (retrieval)

- Document: 2nd qrt 2023.pdf; evidence rank (hybrid): 14; source document rank: 11
- Question: 2023 թվականի երկրորդ եռամսյակում ֆիզիկական անձանցից Կրեդիտ բյուրոյի դեմ քանի դիմում է ստացվել՞
- Answer: 2023 թվականի երկրորդ եռամսյակում (հուլիս-սեպտեմբեր) Կրեդիտ բյուրոյի դեմ ֆիզիկական անձանց կողմից ներկայացվել է 3 դիմում։
- Judge: The system used the wrong quarter's document (3rd qrt 2023) and gave 3 instead of the 4 stated in the 2nd quarter passage; the cited excerpt does not support the question's period. Missing/wrong: The correct answer is 4 (from the 2nd quarter 2023 document, 'Against Credit Bureau; Natural person: 4'). The system answered 3, citing the 3rd quarter 2023 document instead, which is a different reporting period and not the requested one.

### 2nd-qrt-2023-f1ff9f-c2-en — false_abstention (retrieval)

- Document: 2nd qrt 2023.pdf; evidence rank (hybrid): –; source document rank: 8
- Question: How many claims from natural persons against the Credit Bureau were received in Q2 2023?
- Answer: Փաստաթղթերում չկան տվյալներ 2023 թվականի երկրորդ կեսամյակի (ապրիլ-հունիս) համար, որոնք վերաբերում են բացառապես «Կրեդիտային բյուրո»-ի դեմ ներկայացված պահանջների քանակին։

### 3-nd-qrt-2025-fab270-c2-hy — false_abstention (generation)

- Document: 3-nd qrt 2025.pdf; evidence rank (hybrid): 10; source document rank: 6
- Question: 2025 թվականի 3-րդ եռամսյակի վիճակագրության համաձայն, քանի՞ դիմում է ներկայացրել ֆիզիկական անձը ապահովագրական կազմակերպությունների դեմ՝ կապված մեքենայի ապահովագրության (vehicle insurance) հետ;
- Answer: Տրված փաստաթղթերում բացակայում է 2025 թվականի 3-րդ եռամսյակի (հուլիս-սեպտեմբեր) վիճակագրական տվյալները։

### 3-nd-qrt-2025-fab270-c2-en — incorrect (retrieval)

- Document: 3-nd qrt 2025.pdf; evidence rank (hybrid): 12; source document rank: 8
- Question: According to the Q3 2025 statistics, how many claims did natural persons file against insurance organisations in connection with vehicle insurance?
- Answer: 2025 թվականի երրորդ քառորդին (հուլիս-սեպտեմբեր) բնակչությունը ապահովագրող կազմակերպությունների դեմ ներկայացրել է 35 պահանջ, որոնցից 37-ն վերաբերում է տրանսպորտային ապահովագրությանը։ Սակայն S6 փաստաթղթում նշված են 35 պահանջներ, իսկ S8-ում՝ 37, ինչը հակասություն է ստեղծում տվյալների մասին։ Ըստ S8 փաստաթղթի՝ 1474 պահանջներից 37-ը վերաբերում է տրանսպորտային ապահովագրությանը։ S6 փաստաթղթի համաձայն՝ նույն ժամանակահատվածում գրանցվել է 35 պահանջ տրանսպորտային ապահովագրության ոլորտում։
- Judge: The Q3 2025 passage clearly lists 35 vehicle insurance claims from natural persons, which matches the reference, but the system leads with 37 from the Q2 document and frames the answer as a contradiction. The 35 figure appears only as a secondary point, so the answer is incorrect and its attribution is not supported by the cited Q3 excerpt. Missing/wrong: The system's main answer of 37 is wrong for the Q3 2025 document (3-nd qrt 2025.pdf), where vehicle insurance claims by natural persons are 35. The system took 37 from the Q2 2025 document (S8) as its primary answer, and wrongly says the Q3 figure is 1474 and that the two documents conflict. It also cited S8 for a claim about 'the same period' that is not the Q3 source.

### 3-rd-qrt-2024-38127b-c2-hy — incorrect (generation)

- Document: 3-rd qrt 2024.pdf; evidence rank (hybrid): 5; source document rank: 4
- Question: Քանի՞ հայց են ֆիզիկական անձինք ներկայացրել ապահովագրական կազմակերպությունների դեմ 2024 թվականի 3-րդ եռամսյակում՞
- Answer: 2024 թվականի 3-րդ եռամսյակում (հուլիս-սեպտեմբեր) ֆինանսական համակարգի միջնորդի գրասենյակը ստացել է 1,408 հայց։ Սառը տվյալներով՝ այդ ընթացքում ապահովագրական կազմակերպությունների դեմ ներկայացված հայցերի ընդհանուր քանակը 462 է եղել ֆիզիկական անձանց կողմից։ Այդ թվից 447 հայց վերաբերում էր ֆիզիկական անձանց կողմից ներկայացված սեփականության հետ կապված պահանջներին։ Իսկ 15 հայց վերաբերում էր ոչ սեփականության հետ կապված պահանջներին։
- Judge: The system cited a July 2024 monthly statistic instead of the Q3 2024 passage, which states 1237 natural-person claims against insurance organisations, so the key number is wrong; the cited excerpts do support the figures it quoted, but they answer a different question. Missing/wrong: The answer to the question is 1237 claims filed by natural persons against insurance organisations, but the system gave 462 (from a July 2024 monthly document, not the Q3 passage). The 1,408 total figure is also not the asked number.

### 3-rd-qrt-2024-38127b-c2-en — partially_correct (generation)

- Document: 3-rd qrt 2024.pdf; evidence rank (hybrid): 10; source document rank: 3
- Question: How many claims did natural persons file against insurance organisations in the 3rd quarter of 2024?
- Answer: 2024 թվականի 3-րդ եռամսյակում (հուլիս-սեպտեմբեր) բնակչությունը դիմել է 1,237 հոգաբարձուների կանխատեսման գործակալություններին։ Այդ դիմումներից 1,176-ը վերաբերում է CMTPLI (ներառյալ Bureau)-ին, 17-ը՝ սեփականության ապահովագրությանը, 16-ը՝ առողջապահական ապահովագրությանը, և այլն։ Ընդհանուր առմամբ, այդ ընթացքում նաև ստացվել է 4,223 բողոք և 1,408 դիմում։ Ստացված տվյալները վերաբերում են միայն բնակչության դիմումներին և չեն ներառում իրավաբանական անձանց դիմումները։
- Judge: The answer gets 1237 right but garbles the counterparty (insurance organisations) into meaningless Armenian and adds a misleading, unsupported claim about total complaints and claims and about excluding legal entities, while the passage's breakdown itself is reasonably mirrored. Language is hard to understand due to mistranslations. Missing/wrong: The core figure 1237 is correct, but the answer mislabels it as applications to 'հոգաբարձուների կանխատեսման գործակալություններին' (nonsensical translation of insurance organisations), wrongly says 'բնակչությունը դիմել է' generally, adds unsupported figures 4,223 complaints and 1,408 claims as if they were natural person claims in S3 context, and misstates property insurance as 'սեփականության ապահովագրություն' with mixed categories; it also claims 'legal entities excluded' which is not stated in the passage.

### 3-rd-qrt-2022-b6f7f2-c3-hy — incorrect (generation)

- Document: 3-rd-qrt-2022.pdf; evidence rank (hybrid): 6; source document rank: 6
- Question: Ֆինանսական համակարգի միջնորդի գրասենյակը 2022 թվականի հուլիս–սեպտեմբեր ամիսներին քանի բողոք է ստացել:
- Answer: 2022 թվականի հուլիս ամսին ֆինանսական համակարգի միջնորդի գրասենյակը ստացել է 1,282 բողոք։ Օգոստոս ամսվա ընթացքում ստացված բողոքների թիվը կազմել է 1,227-ը։ Սեպտեմբեր ամսին գրասենյակը ստացել է 1,427 բողոք։
- Judge: The question asks for the total number of complaints received July–September 2022, which the passage states is 4,103; the system only listed monthly numbers and never provided the sum, so it misses the key fact. The monthly figures it cites are partly drawn from a chart with ambiguous labeling. Missing/wrong: The system answered a different question: it gave monthly figures (July 1,282, August 1,227, September 1,427) instead of the total for July–September, which is 4,103 complaints per the source passage. Also the July and August figures are taken from a chart of an annual report whose data labels are ambiguous; the September figure of 1,427 is supported by the September report, but the answer never gives the requested quarterly total of 4,103.

### 3rd-qrt-2023-5bfbea-c2-hy — incorrect (retrieval)

- Document: 3rd qrt 2023.pdf; evidence rank (hybrid): 16; source document rank: 4
- Question: 2023 թվականի երրորդ եռամսյակում ֆինանսական համակարգի միջնորդի գրասենյակին ֆիզիկական անձանց կողմից փոխանցման կազմակերպությունների դեմ քանի հայց է ներկայացվել՞:
- Answer: 2023 թվականի երրորդ եռամսյակում (հուլիս-սեպտեմբեր) ֆինանսական համակարգի միջնորդի գրասենյակը ստացել է 1,426 հայց, որոնցից կոնկրետ տեսակների բաշխումը նշված փաստաթղթերում չէ։ Փաստաթղթերում առկա են տվյալներ այլ կազմակերպությունների դեմ ներկայացված հայցերի մասին. օրինակ՝ ֆինանսական կազմակերպությունների դեմ՝ 1,115 հայց (S4), բանկերի դեմ՝ 111 հայց (S4), վարկային կազմակերպությունների դեմ՝ 10 հայց (S4)։ Ֆիզիկական անձանց կողմից փոխանցման կազմակերպությունների դեմ ներկայացված հայցերի ճշգրիտ քանակը 2023 թվականի երրորդ եռամսյակի համար փաստաթղթերում նշված չէ, թեև 2024 թվականի մարտի տվյալներում այդ ցուցանիշը 
- Judge: The system missed the directly stated value of 13 natural-person claims against money transfer organizations in S4, and made unsupported claims about totals and other categories instead. Missing/wrong: The source passage states 'Against money transfer organizations; Natural person: 13', so the correct answer is 13 claims by natural persons. The system instead said the number was not stated, and also invented figures such as 1,426 total claims (which is the number of settled claim statements, not received claims), 1,115 financial organisation claims, and a March 2024 figure of 4 that it wrongly used.

### 3rd-qrt-2023-5bfbea-c2-en — incorrect (retrieval)

- Document: 3rd qrt 2023.pdf; evidence rank (hybrid): 16; source document rank: 7
- Question: How many claims did natural persons file against money transfer organisations with the Office of the Financial System Mediator in Q3 2023?
- Answer: 2023 թվականի երրորդ քառորդում (հուլիս-սեպտեմբեր) բնակչությունը գումարի հոսքի կազմակերպությունների դեմ ներկայացրել է 28 պահանջ։
- Judge: The system's figure of 28 comes from a different document and period (Q2 2025), not the Q3 2023 passage, which lists 13 natural person claims against money transfer organizations; the answer is also in a mixed, partly garbled Armenian phrasing. Missing/wrong: The system cited the 2nd quarter 2025 document (28 claims) instead of the 3rd quarter 2023 passage; the correct answer is 13 natural person claims against money transfer organisations.

### 4-nd-qrt-2025-e95c76-c2-en — incorrect (retrieval)

- Document: 4-nd qrt 2025.pdf; evidence rank (hybrid): 12; source document rank: 8
- Question: In Q4 2025, how many claims from natural persons concerning vehicle insurance were received by the Financial System Mediator's Office?
- Answer: Միջոցների համակարգի միջնորդի գրասենյակը 2025 թվականի 4-րբ եռամսյակում (հուլիս-սեպտեմբեր) ստացել է 37 բնափեսաների կողմից ներկայացված պահանջներ, որոնք վերաբերում են տրանսպորտային ապահովագրությանը։ Այս ընթացքում ընդհանուր առմամբ 1474 պահանջ էր ստացվել ապահովագրական կազմակերպությունների դեմ, որոնց մեծ մասը (1394-ը) վերաբերում էր CMTPLI (ներառյալ Bureau) ապահովագրությանը։ Տրանսպորտային ապահովագրության (Vehicle insurance) դեպքերի թիվը կազմել է 37, իսկ առողջապահական ապահովագրության դեպքերը՝ 22։ Համեմատության համար նշենք, որ նախորդ եռամսյակում (սեպտեմբեր 2024) տրանսպորտային ապահովագրության պահանջների 
- Judge: The answer draws on the wrong quarter's document, so the key figure 37 contradicts the cited Q4 2025 value of 66, and many claims are attributed to excerpts that do not match the question's period. The Armenian is also garbled in places (e.g., 'Միջոցների համակարգի միջնորդ', 'բնափեսաների'). Missing/wrong: The system used the Q2 2025 document (2-nd qrt 2025.pdf) instead of Q4 2025 (4-nd qrt 2025.pdf). The correct answer is 66 natural-person vehicle insurance claims from the Q4 2025 passage; the system gave 37. It also mislabelled the period as July-September and gave wrong totals (1474 vs 1741 in Q4, health insurance 22 vs 33), and cited a 2024 and 2023 comparison not asked for.

### 4-rd-qrt-2024-4e24d4-c3-hy — false_abstention (retrieval)

- Document: 4-rd qrt 2024.pdf; evidence rank (hybrid): 13; source document rank: 13
- Question: Ֆինանսական համակարգի միջնորդի 2024 թվականի 4-րդ եռամսյակի վիճակագրության համաձայն, քանի՞ դիմում ներկայացրին ֆիզիկական անձինք ապահովագրական կազմակերպությունների դեմ CMTPLI (ներառյալ Բյուրո) հիմքով։
- Answer: Տրված փաստաթղթերում պարունակվող տվյալները վերաբերում են միայն 2024 թվականի առաջին եռամսյակին (հունվար-մարտ) և 2024 թվականի երկրորդ եռամսյակին (ապրիլ-հունիս), սակայն բացակայում է 2024 թվականի 4-րդ եռամսյակի վիճակագրական տեղեկատվություն։

### 4th-qrt-2022-87d45a-c3-hy — false_abstention (generation)

- Document: 4th qrt 2022.pdf; evidence rank (hybrid): 5; source document rank: 7
- Question: 2022 թվականի 4-րդ եռամսյակի վիճակագրության համաձայն, քանի՞ պահանջ է ֆիզիկական անձանց կողմից ներկայացվել Վարկային բյուրոյի (Credit Bureau) դեմ։
- Answer: Տրված փաստաթղթերում բացակայում է 2022 թվականի 4-րդ եռամսյակի (հուլիս-սեպտեմբեր) վիճակագրական տվյալները, որոնք պարունակում են պահանջների մանրամասները Վարկային բյուրոյի դեմ։

### 4th-qrt-2022-87d45a-c3-en — false_abstention (generation)

- Document: 4th qrt 2022.pdf; evidence rank (hybrid): 4; source document rank: 5
- Question: According to the Q4 2022 statistics, how many claims were submitted by natural persons against the Credit Bureau?
- Answer: Տրված փաստաթղթերում չկա Q4 2022 (հոկտեմբեր-դեկտեմբեր) տարիքային վիճակագրությունը, որտեղ նշված է բնականոն անձանց կողմից դիմումների քանակը Կրեդիտային գրասենյակի (Credit Bureau) դեմ։

### 5-2-94f92a-c11-en — false_abstention (generation)

- Document: 5 (2).pdf; evidence rank (hybrid): 6; source document rank: 6
- Question: If a loan is repaid early during the first year of the contract, what is the maximum percentage of the prepaid amount that the bank can charge as a one-time penalty?
- Answer: Տրված փաստաթղթերում չկա տեղեկություն, որը սահմանում է վաղաժամկետ վարկի վճարման դեպքում բանկի կողմից կիրառվելիք առավելագույն պատժամիջոցի (շտրաֆ) տոկոսադրույքը։

### 6-2-afe19c-c1-en — partially_correct (retrieval)

- Document: 6 (2).pdf; evidence rank (hybrid): –; source document rank: –
- Question: How is the review process at the Mediator described: is it simple and short, or complicated and lengthy?
- Answer: Միջնորդի կողմից գործընթացը ներառում է պահանջի ուղարկում հակառակ կողմին՝ խնդրելով ներկայացնել գրավոր բացատրություններ և ապացույցներ։ Եթե կողմերը համաձայնության չեն գալիս, միջնորդը կարող է երկարաձգել դիտարկման ժամկետը 14 աշխատանքային օրով՝ ավելի խորը ստուգումների կամ բանավոր քննարկումների կազմակերպման համար։ Միջնորդը վերլուծում է կողմերի դիրքորոշումները և ապացույցները, որպեսզի կայացնի վերջնական որոշում, որը դառնում է կապվող երկու կողմերի համար։ Պահանջվող փաստաթղթերի և ապացույցների (օրինակ՝ ավտոմեքենաների դիրքերը ցույց տվող լուսանկարներ) ճիշտ մեկնաբանումը կարող է պահանջել մանրամասն քննարկում և կա
- Judge: The system answers 'complicated and lengthy', contradicting the passage's statement that the review process is simple and short without hassle. Its details about the steps are partly drawn from case-study excerpts rather than the cited general description, so faithfulness is only partial. Missing/wrong: The answer fails to state the key fact that the review process is simple and short, without hassle (պարզ և կարճ, առանց քաշքշուկների), which the passage explicitly says. Instead it describes a multi-step, potentially lengthy process, which contradicts the passage's framing. The 14-working-day extension and oral hearings come from the case excerpts (S1, S5), not from the Mediator's general description in the passage.

### 6-2-afe19c-c5-en — incorrect (retrieval)

- Document: 6 (2).pdf; evidence rank (hybrid): –; source document rank: –
- Question: Which website can be used to get additional information about the Mediator's office, according to this brochure?
- Answer: Օգտատերը կարող է լրացուցիչ տեղեկություն ստանալ Բանկային համակարգի միջնորդի գրասենյակի պաշտոնական կայքէջից, որը ներկայացնում է դիմելու քայլերը և պահանջվող փաստաթղթերը։ Կայքի միջոցով հնարավոր է ոչ միայն դիմումներ ուղարկել, այլև առցանց հետևել դեպքի ընթացքին։ Տեղեկատվությունը տարածվում է նաև «Facebook» և «YouTube» սոցիալական ցանցերի միջոցով, որտեղ հրապարակվում են գրասենյակի գործունեության նորություններ և ֆինանսական գրագիտության նյութեր։
- Judge: The system fails to identify www.fsm.am, the key fact, and its claims about the website's contents are only loosely based on S5 while the 'Banking system mediator' name is not in the cited text. Missing/wrong: The passage says additional information about the Mediator's office can be obtained from the Mediator's office website www.fsm.am (and also abcfinance.am). The system answer never names the website and instead describes a generic 'Banking system mediator' website, which is not supported by the cited excerpts; S5 does not give a URL.

### 98257ec-commission-recommendation-of-30-da5634-c13-hy — partially_correct (generation)

- Document: 98257ec_ commission recommendation of 30 march 1998-l_11519980417en00310034.pdf; evidence rank (hybrid): 5; source document rank: 1
- Question: Ինչ երաշխիքներ են նախատեսված Եվրամիության 1998 թվականի մարտի 30-ի հանձնարարականում՝ սպառողների համար պրոցեդուրայի արդյունավետությունն ապահովելու համար։
- Answer: 1998 թվականի մարտի 30-ի հանձնարարականը սպառողների համար պրոցեդուրայի արդյունավետությունն ապահովելու նպատակով նախատեսում է, որ սպառողը պետք է ունենա հասանելիություն պրոցեդուրային առանց իրավաբանական ներկայացուցչի կիրառման պարտադրության։ Հանձնարարականը նաև պահանջում է, որ պրոցեդուրան լինի վճարովի չէ կամ ունենա միջին ծախսեր, ինչպես նաև որ դատարկ ժամանակահատվածները գործընթացի սկզբից մինչև որոշում ընդունումը լինեն կարճատև։ Արդյունավետության երաշխիքների շարքում նշվում է նաև, որ համապատասխան մարմինը պետք է ունենա ակտիվ դեր՝ թույլ տալով այն հաշվի առնել բոլոր գործոնները, որոնք նպաստում են վեճի կարգավորմ
- Judge: All four guarantees from the passage are covered (access without legal representative, free or moderate cost, short time to decision, active competent body), and the extra details are supported by the cited excerpt. However, the Armenian wording has an odd phrase ('դատարկ ժամանակահատվածները') and the cost phrasing is imprecise, so the language is only acceptable. Missing/wrong: Point [2] says the procedure is 'վճարովի չէ կամ ունենա միջին ծախսեր' which garbles 'free of charge or moderate costs' into 'not paid or average costs' (roughly ok but awkward); point [2] also says 'դատարկ ժամանակահատվածները' (empty periods) instead of 'short periods'; the core guarantees are all present though. Point [4] and [5] are extra details from S1, supported by the excerpt.

### 98257ec-commission-recommendation-of-30-da5634-c13-en — partially_correct (generation)

- Document: 98257ec_ commission recommendation of 30 march 1998-l_11519980417en00310034.pdf; evidence rank (hybrid): 5; source document rank: 1
- Question: What guarantees does the 30 March 1998 Commission Recommendation provide to ensure the effectiveness of the consumer dispute procedure?
- Answer: Ըստ 1998 թվականի մարտի 30-ի Եվրոպական համայնքների Կոմիսիայի խորհուրդը, գործընթացի արդյունավետությունը երաշխավորվում է այնպիսի միջոցներով, որոնք ապահովում են սպառողի հասանելիությունը գործընթացին՝ առանց պարտավորված լինելու օգտագործել օրինական ներկայացուցչի։ Գործընթացը պետք է լինի վճարովի կամ ունենա միայն մեղմված վճարներ, ինչպես նաև ընթացակարգից դիմումի մատուցման և որոշում կայացման միջև պետք է անցնի միայն կարճ ժամանակահատված։ Այս երաշխիքները նախատեսված են այն բանի համար, որ սպառողները կարողանան արդյունավետորեն լուծել իրենց տարաձայնությունները դատարանային գործընթացի բարձր ծախսերի և երկարատևության 
- Judge: The answer correctly covers access without a legal representative and short periods, but it misstates the cost guarantee as 'paid' and omits the active-role guarantee. Some concluding claims go beyond the cited principle text. Missing/wrong: The answer omits the guarantee that the competent body is given an active role in facilitating settlement. Point 2 wrongly says the procedure should be 'paid' (վճարովի), which contradicts the source's 'free of charges or of moderate costs'. Points 3 and 5 add claims about court costs and objectives that the cited excerpts only loosely support.

### annual-report-2022-8a3b90-c79-hy — partially_correct (generation)

- Document: Annual Report 2022.pdf; evidence rank (hybrid): 5; source document rank: 1
- Question: 2022 թվականի տարեկան հաշվետվության համաձայն, ապահովագրական ընկերությունների դեմ ներկայացված բոլոր բողոքներից որքա՞ն տոկոսն էր վերաբերում CMTPL-ին (պարտադիր ավտոմոբիլային քաղաքացիական պատասխանատվության ապահովագրություն)։
- Answer: 2022 թվականին ապահովագրական ընկերությունների և Հայաստանի Ավտոմեքենաների Ապահովագրական Վարչության (AMIB) դեմ ներկայացված բողոքներից CMTPL-ին վերաբերողները կազմել են 96.08%-ը։ Այս տվյալները հիմնված են 5,134 ընդհանուր բողոքների վրա, որոնցից 4,933-ը վերաբերում էին պարտադիր ավտոմոբիլային քաղաքացիական պատասխանատվության ապահովագրությանը։
- Judge: The system's answer of 96.08% conflicts with the passage's 92.89% for complaints against insurance companies, though its cited table does genuinely show 96.08% for a related but different base; the numbers are faithful to S3 but answer the wrong statistic. Missing/wrong: The passage states 92.89% of complaints against insurance companies concerned CMTPL; the system instead gave 96.08%, which comes from a different table (claims investigated, including Motor Insurers' Bureau, against insurance companies and AMIB) and is not the figure the question asks for.

