# Q&A accuracy report

- Dataset: `qa_fsm_laws_v1.jsonl` (76 items: 75 answerable, 1 out-of-scope)
- Generator: `qwen/qwen3.5-35b-a3b`; judge: `anthropic/claude-haiku-5.5`; time: 2026-12-07T08:15:24+00:00
- Estimated cost (USD): 0.081

## Headline

| Metric | Value |
|---|---|
| accuracy | 0.627 |
| strict_accuracy | 0.573 |
| answered_rate | 0.733 |
| false_abstention_rate | 0.267 |
| correct_abstention_rate | 1.000 |
| faithful_rate | 0.800 |
| cites_source_document_rate | 0.945 |
| cites_evidence_rate | 0.909 |
| numeric_facts_rate | 0.838 |
| armenian_answer_rate | 1.000 |
| judge_language_good_rate | 0.982 |
| repair_rate | 0.000 |
| infrastructure_errors | 0 |

`accuracy` counts correct = 1, partially correct = 0.5, wrong or abstained = 0 over answerable items.

## Outcomes and failure stage

| Outcome | Count |
|---|---|
| correct | 43 |
| correct_abstention | 1 |
| false_abstention | 20 |
| incorrect | 4 |
| partially_correct | 8 |

Failure stage: `retrieval` = the evidence chunk was not in the hybrid top 10; `generation` = it was retrieved but the answer was wrong or abstained.

| Stage | Count |
|---|---|
| generation | 17 |
| retrieval | 15 |

## Retrieval (rank of the first chunk containing the expected evidence)

| Variant | target | R@1 | R@5 | R@10 | R@20 | MRR |
|---|---|---|---|---|---|---|
| dense | evidence | 0.427 | 0.680 | 0.787 | 0.907 | 0.541 |
| dense | document | 0.653 | 0.853 | 0.933 | 0.960 | 0.737 |
| lexical | evidence | 0.040 | 0.067 | 0.093 | 0.160 | 0.062 |
| lexical | document | 0.053 | 0.200 | 0.320 | 0.440 | 0.126 |
| hybrid | evidence | 0.320 | 0.627 | 0.787 | 0.907 | 0.463 |
| hybrid | document | 0.547 | 0.800 | 0.933 | 0.960 | 0.663 |

Latency per answer (s): p50 2.580, p95 4.610, max 13.540. Mean generator prompt: 3665 tokens.

## Breakdown

| language | n | accuracy | strict_accuracy | answered_rate | faithful_rate | hybrid_evidence_recall@10 |
|---|---|---|---|---|---|---|
| hy | 76 | 0.627 | 0.573 | 0.733 | 0.800 | 0.787 |

| category | n | accuracy | strict_accuracy | answered_rate | faithful_rate | hybrid_evidence_recall@10 |
|---|---|---|---|---|---|---|
| abstention | 1 | – | – | – | – | – |
| date | 2 | 0.250 | 0.000 | 0.500 | 0.000 | 1.000 |
| definition | 2 | 1.000 | 1.000 | 1.000 | 0.500 | 1.000 |
| fact | 10 | 0.600 | 0.500 | 0.800 | 0.625 | 1.000 |
| number | 53 | 0.604 | 0.585 | 0.679 | 0.889 | 0.698 |
| procedure | 8 | 0.812 | 0.625 | 1.000 | 0.750 | 1.000 |

| knowledge base | n | accuracy | strict_accuracy | answered_rate | faithful_rate | hybrid_evidence_recall@10 |
|---|---|---|---|---|---|---|
| FSM-docs | 75 | 0.627 | 0.573 | 0.733 | 0.800 | 0.787 |
| FSM-docs, Օրենքներ | 1 | – | – | – | – | – |

## Weakest documents (lowest accuracy first)

| document | n | accuracy | strict_accuracy | answered_rate | faithful_rate | hybrid_evidence_recall@10 |
|---|---|---|---|---|---|---|
| 1st quarter.pdf | 1 | 0.000 | 0.000 | 0.000 | – | 1.000 |
| 3-rd qrt 2024.pdf | 1 | 0.000 | 0.000 | 0.000 | – | 1.000 |
| April 2021.pdf | 1 | 0.000 | 0.000 | 0.000 | – | 1.000 |
| April 2024.pdf | 1 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| April 2026.pdf | 1 | 0.000 | 0.000 | 1.000 | 1.000 | 0.000 |
| Charter.pdf | 1 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| Customary business practice of banks concerning consecutive mortgage.pdf | 1 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| Customary business practice regarding pawnshops notifying in writing the pledgor before sale of collateral.pdf | 1 | 0.000 | 0.000 | 1.000 | 0.000 | 1.000 |
| December 2022.pdf | 1 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| December 2025.pdf | 1 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| January 2025.pdf | 1 | 0.000 | 0.000 | 1.000 | 1.000 | 0.000 |
| July 2025.pdf | 1 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| June 2022.pdf | 1 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| Law on Funded Pensions.pdf | 1 | 0.000 | 0.000 | 0.000 | – | 1.000 |
| March 2026.pdf | 1 | 0.000 | 0.000 | 0.000 | – | 1.000 |
| November 2022.pdf | 1 | 0.000 | 0.000 | 0.000 | – | 1.000 |
| November 2024.pdf | 1 | 0.000 | 0.000 | 0.000 | – | 1.000 |
| October 2023.pdf | 1 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| October 2025 (1).pdf | 1 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| case study 10.pdf | 1 | 0.000 | 0.000 | 0.000 | – | 1.000 |
| claim lodged against an insurance company in connection with insurance indemnification.pdf | 2 | 0.000 | 0.000 | 0.000 | – | 0.500 |
| 3-rd-qrt-2022.pdf | 2 | 0.500 | 0.500 | 1.000 | 1.000 | 0.500 |
| Case Study 2.pdf | 1 | 0.500 | 0.000 | 1.000 | 0.000 | 1.000 |
| Case study 13.pdf | 1 | 0.500 | 0.000 | 1.000 | 1.000 | 1.000 |
| Customary business practice regarding insurance companies setting a timeframe for clients to get documents required for insurance indemnification.pdf | 1 | 0.500 | 0.000 | 1.000 | 0.000 | 1.000 |

## Failed or partial items (32; first 40)

### 1st-quarter-fd51d7-c4-hy — false_abstention (generation)

- Document: 1st quarter.pdf; evidence rank (hybrid): 6; source document rank: 6
- Question: Ֆինանսական համակարգի միջնորդի կողմից 2022 թվականի հունվար-մարտ ամիսներին քննված և կարգավորված հայտարարությունների ընդհանուր քանակը որքա՞ն է և հաճախորդներին ինչ գումար է փոխհատուցվել։
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### 3-rd-qrt-2024-38127b-c2-hy — false_abstention (generation)

- Document: 3-rd qrt 2024.pdf; evidence rank (hybrid): 5; source document rank: 3
- Question: Քանի՞ հայց են ֆիզիկական անձինք ներկայացրել ապահովագրական կազմակերպությունների դեմ 2024 թվականի 3-րդ եռամսյակում՞
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### 3-rd-qrt-2022-b6f7f2-c4-hy — incorrect (retrieval)

- Document: 3-rd-qrt-2022.pdf; evidence rank (hybrid): –; source document rank: –
- Question: 2022 թվականի հուլիս-սեպտեմբեր ամիսներին Ֆինանսական համակարգի միջնորդը քանի AMD փոխհատուցում է ապահովել հաճախորդներին հայցերի գծով:
- Answer: 2022 թվականի հուլիս ամսին Ֆինանսական համակարգի միջնորդը հաճախորդներին ապահովել է 22,487,067 AMD փոխհատուցում։ 2022 թվականի սեպտեմբեր ամսին Ֆինանսական համակարգի միջնորդը հաճախորդներին ապահովել է 24,848,812 AMD փոխհատուցում։ Տրված փաստաթղթերում 2022 թվականի օգոստոս ամսվա վերաբերյալ տեղեկատվություն բացակայում է, հետևաբար հուլիս-սեպտեմբեր ամիսների ընդհանուր գումարը չի կարելի հաշվարկել։
- Judge: The source passage explicitly gives the July-to-September total of 70,577,545 AMD, but the system instead claimed the total cannot be computed and only reported partial monthly figures. Its cited excerpts are accurately reflected, but it fails to answer the question. Missing/wrong: The system claimed August data was missing and refused to give the Q3 total; the cited July and September excerpts are real, but the question asks for the July-September total, which the source passage directly states as 70,577,545 AMD (from 1,310 claim statements). The system's answer misses this key fact.

### april-2021-d9b185-c1-hy — false_abstention (generation)

- Document: April 2021.pdf; evidence rank (hybrid): 6; source document rank: 6
- Question: 2021 թվականի ապրիլին ապահովագրական ընկերությունների դեմ ներկայացված պահանջներից քանիսն էին վերաբերում ՄՏՊԼԻ ապահովագրությանը՝ ըստ Ֆինանսական համակարգի միջնորդի ամփոփագրի?
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### april-2024-40d6b2-c3-hy — false_abstention (retrieval)

- Document: April 2024.pdf; evidence rank (hybrid): –; source document rank: 1
- Question: Ֆինանսական համակարգի միջնորդի գրասենյակը 2024 թվականի ապրիլին քանի հայտարարություն է քննարկել և կարգավորել, և ինչ գումար է հաճախորդներին փոխհատուցվել:
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### april-2026-83a953-c3-hy — incorrect (retrieval)

- Document: April 2026.pdf; evidence rank (hybrid): 15; source document rank: 2
- Question: Ապրիլ 2026-ի վիճակագրության համաձայն, Ֆինանսական համակարգի միջնորդի գրասենյակում քննված և կարգավորված պահանջների արդյունքում հաճախորդներին ընդամենը որքա՞ն գումար է փոխհատուցվել:
- Answer: Ապրիլ-հունիս ամիսներին Ֆինանսական համակարգի միջնորդի գրասենյակը քննել և կարգավորել է 1,888 պահանջ, որի արդյունքում հաճախորդներին փոխհատուցվել է 139,403,521 AMD գումար։ Միայն հունիս ամսվա համար տվյալները ցույց են տալիս, որ քննվել և կարգավորվել է 679 պահանջ, որի արդյունքում հաճախորդներին փոխհատուցվել է 47,620,645 AMD։
- Judge: The system used the wrong reporting period; the April 2026 source passage states 702 settled claims and 47,158,507 AMD compensated, which the system never reports. Its cited excerpts do support its numbers, so it is faithful to them, but they do not answer the question. Missing/wrong: The question asks for April 2026 statistics (702 claims, 47,158,507 AMD). The system answered with April-June totals (1,888 claims, 139,403,521 AMD) and June figures (679 claims, 47,620,645 AMD) instead, answering a different period.

### case-study-2-9df086-c4-hy — partially_correct (generation)

- Document: Case Study 2.pdf; evidence rank (hybrid): 1; source document rank: 1
- Question: Բանկը բողոքարկե՞լ է Միջնորդի որոշումը և ո՞ր փուլում է գործը այժմ:
- Answer: Միջնորդի որոշումը բողոքարկել է բանկը մի քանի գործերում, օրինակ՝ Դեպք 2-ում, Դեպք 15-ում, Դեպք 6-ում և Դեպք 5-ում։ Դեպք 2-ում, Դեպք 15-ում և Դեպք 6-ում գործի քննությունը ներկայումս ընթացքում է։ Դեպք 5-ում Երևանի առաջին ատյանի ընդհանուր իրավասության դատարանը մերժել է բանկի դիմումը՝ չեղարկելու Միջնորդի որոշումը, սակայն բանկը բողոք է ներկայացրել վերաքննիչ դատարան, որի քննությունը ներկայումս ընթացքում է։ Մյուս դեպքերում (Դեպք 4, Դեպք 7, Դեպք 8) բանկը չի բողոքարկել Միջնորդի որոշումը։
- Judge: The core fact (Bank challenged, case under examination) is correct and supported by S1, but the answer expands into multiple cases and the framing of the answer as a list of cases is not what the source passage asks, with some claims resting on excerpts from other documents. Missing/wrong: The answer correctly says the Bank challenged the decision and the examination is ongoing, but it goes beyond the source passage by listing other cases (Case 2, 15, 6, 5) that the cited excerpt S1 does not mention as a list; the core answer is in the passage. The cited S1 supports only the single case, so the broad multi-case claims are only supported by other excerpts, and the answer addresses a broader set than the question asks.

### case-study-13-65a9d7-c2-hy — partially_correct (generation)

- Document: Case study 13.pdf; evidence rank (hybrid): 1; source document rank: 1
- Question: Մեղքի աստիճանը որոշել հնարավոր չլինելու դեպքում, ինչպե՞ս է բաշխվում համատեղ վնաս պատճառած անձանց պատասխանատվությունը՝ ըստ Միջնորդի որոշման (Case study 13)։
- Answer: Եթե հնարավոր չէ որոշել համատեղ վնաս պատճառած անձանց մեղքի աստիճանը, ապա նրանց պատասխանատվությունը համարվում է հավասար։ Նմանատիպ իրավիճակում, երբ հնարավոր չէ հստակ առանձնացնել յուրաքանչյուր բախումից առաջացած վնասները, համարվում է, որ յուրաքանչյուր բախումից առաջացած վնասը հավասար է։
- Judge: The core fact (equal liability when fault cannot be determined) is correctly stated in Armenian and supported by S1, while the added collision-damage rule is accurate to the passage but beyond what the question asked. Overall the answer is correct on the essential point and faithful to the cited excerpts. Missing/wrong: The system's first sentence correctly states that liability is equal when fault degree cannot be determined, but its second point about separating damages from collisions is extra detail; the answer is mostly right but the second paragraph wanders from the question about fault-based liability distribution. It does not mention that liability is joint and several or that the default is proportional to fault, which is context rather than strictly required.

### charter-212eb2-c7-hy — false_abstention (retrieval)

- Document: Charter.pdf; evidence rank (hybrid): –; source document rank: –
- Question: Ինչ չափի տարեկան մանդատորային վճար է սահմանված ապահովագրական միջնորդների համար Հիմնադրամի կանոնադրության համաձայն։
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### customary-business-practice-of-banks-con-215dc8-c1-hy — false_abstention (retrieval)

- Document: Customary business practice of banks concerning consecutive mortgage.pdf; evidence rank (hybrid): 12; source document rank: 5
- Question: Բանկերի սովորութային գործելակերպի մասին փաստաթղթում, հաջորդական հիփոթեքի համաձայնություն տալու դիմաց բանկի վարչության սահմանած վճարի առավելագույն գումարը և տոկոսը որքա՞ն են:
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### customary-business-practice-regarding-in-a77ea4-c0-hy — partially_correct (generation)

- Document: Customary business practice regarding insurance companies setting a timeframe for clients to get documents required for insurance indemnification.pdf; evidence rank (hybrid): 1; source document rank: 1
- Question: Ֆինանսական համակարգի միջնորդի գրասենյակը ե՞րբ հարցում ուղարկեց Հայաստանում գործող բոլոր ապահովագրական ընկերություններին՝ ապահովագրական հատուցում վճարելու կամ չվճարելու որոշման ժամկետների մասին։
- Answer: Ֆինանսական համակարգի միջնորդի գրասենյակը հարցում է ուղարկել Հայաստանում գործող բոլոր ապահովագրական ընկերություններին 2024 թվականի մարտի 28-ին՝ պարզելու, թե երբ են ընկերությունները որոշում կայացնում ապահովագրական հատուցում վճարելու կամ չվճարելու վերաբերյալ։
- Judge: The answer gives the correct date (March 28) and is fluent Armenian, but the year 2024 is not supported by the cited excerpts and is an unverified addition. Missing/wrong: The system adds the year 2024, which the passage does not state; it only says 'of this year'. The core date, March 28, is correct.

### customary-business-practice-regarding-pa-d6ccdb-c1-hy — incorrect (generation)

- Document: Customary business practice regarding pawnshops notifying in writing the pledgor before sale of collateral.pdf; evidence rank (hybrid): 7; source document rank: 1
- Question: Ինչ մեխանիզմ է նախատեսված գրավի առարկայի ուղղակի վաճառքի դեպքում, ըստ գրավատների դիրքորոշման՝ որը վերաբերում է Քաղաքացիական օրենսգրքի 249-րդ հոդվածի 2-րդ մասում նշված երկամսյա ժամկետին;
- Answer: Ըստ փաստաթղթերի՝ գրավատների սովորական գործնական պրակտիկայում, եթե Քաղաքացիական օրենսգրքի 255-րդ հոդվածով հատուկ կարգ չի սահմանված, կիրառվում է 249-րդ հոդվածի 2-րդ մասի 3-րդ կետի ընդհանուր կանոնը, ըստ որի՝ զբաղեցման մասին ծանուցումը պարտավորվածին ուղարկելուց երկու ամիս անց գրավատիրոջը իրավունք է տրվում գրավատիրոջ անունից գրավի առարկան իրացնել ուղղակի վաճառքի կամ հանրային աճուրդի միջոցով։ Այս երկամսյա ժամկետը համարվում է դիսպոզիտիվ բնույթի, ինչը նշանակում է, որ գրավատուի և գրավատիրոջ միջև կնքված պայմանագրով կարելի է սահմանել վաճառքի այլ ժամկետներ, որոնք չեն հակասում քաղաքացիական օրենսդրությանը։ 
- Judge: The system answer misses the pawnshops' stated position that the Article 249(2) two-month period does not apply and that Article 255(7) customary practice governs, instead presenting the general two-month rule as the applicable one. Its claims about the dispositive nature come from S1 but do not answer the question about the mechanism the pawnshops claim applies. Missing/wrong: The system answer states the general two-month rule applies to pawnshops, but the source says some pawnshops argue the two-month period of Article 249(2) does not apply and that they follow Article 255(7) under customary business practice. The key fact (pawnshops' position that the two-month period does not apply and they follow Article 255(7)) is missing and inverted.

### december-2022-363481-c2-hy — false_abstention (retrieval)

- Document: December 2022.pdf; evidence rank (hybrid): –; source document rank: 10
- Question: Ֆինանսական համակարգի միջնորդի մոտ 2022 թվականի դեկտեմբերին քանի պահանջագիր է քննվել և կարգավորվել, և հաճախորդներին ընդամենը որքան գումար է փոխհատուցվել?
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### december-2025-50475e-c3-hy — false_abstention (retrieval)

- Document: December 2025.pdf; evidence rank (hybrid): –; source document rank: 1
- Question: Ինչքան գումար փոխհատուցվեց հաճախորդներին 2025 թվականի դեկտեմբերին Ֆինանսական համակարգի միջնորդի կողմից քննված և կարգավորված հայտերի արդյունքում?
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### fsm-law-07-08-24-eng-50d59f-c13-hy — partially_correct (generation)

- Document: FSM Law_07.08.24_eng.pdf; evidence rank (hybrid): 3; source document rank: 2
- Question: Եթե հայցը ներկայացնում է հաճախորդի ներկայացուցիչը, ինչ փաստաթղթեր պետք է կցվեն հայցին ըստ Ֆինանսական համակարգի միջնորդավորման մասին օրենքի 9-րդ հոդվածի?
- Answer: Եթե հայցը ներկայացնում է հաճախորդի ներկայացուցիչը, հայցին պետք է կցվի ներկայացուցչի լիազորությունները հաստատող լիազորագրի պատճենը։ Նորացված տարբերակի համաձայն՝ կցվում է նաև ներկայացուցչի ինքնությունը հաստատող փաստաթղթի պատճենը։
- Judge: The system answer captures both required documents (procuration and identity document copy), but its first point cites the older version (S1) that only mentions a procuration copy, creating an inconsistent and partly misleading presentation; the identity document requirement is supported only by S3, which is the cited source for point 2. Missing/wrong: The answer omits that the procuration must be duly issued (original/valid procuration, not just a copy) and attributes the identity document requirement to a newer version; the system answer's first point says only a copy of the procuration is needed, whereas the passage in S3 requires a duly issued procuration and a copy of the representative's identity document. The reference answer requires both the procuration and a copy of the identity document, which the system does include in point 2 but frames as a version update.

### fraud-c18c90-c1-hy — partially_correct (generation)

- Document: Fraud.pdf; evidence rank (hybrid): 1; source document rank: 1
- Question: Ֆինանսական կազմակերպությունը ինչու՞ է մերժում հաճախորդի պահանջը մոբայլ բանկինգի խաբեության գործով և ինչ պայմանով է պատասխանատվությունը դնում հաճախորդի վրա՞:
- Answer: Ֆինանսական կազմակերպությունը մերժում է հաճախորդի պահանջը, քանի որ հաճախորդի մուտքանունը և գաղտնաբառը (հաստատման տվյալները) հայտնվել են երրորդ անձի մոտ, ինչի հետևանքով կատարվել են լիազորված գործարքներ։ Ըստ «Բանկային ծառայությունների մատուցման» պայմանագրի՝ հաճախորդը պարտավորվել է պահպանել գաղտնիությունը, և եթե տվյալները բացահայտվեն, բոլոր բացասական հետևանքները կրում է հաճախորդը։ Պայմանագրի համաձայն՝ մուտքանունը և գաղտնաբառը, որոնց միջոցով կատարվում է նույնականացում, կրում են նույն իրավական ուժը, ինչ թղթային ստորագրությունը, և բանկը չի կրում պատասխանատվություն հաճախորդի կողմից տվյալների երրորդ ան
- Judge: The core reason and the condition (customer bears consequences if credentials are disclosed) are correct and supported by S1, but point [4] draws on an unrelated annual report excerpt and point [3] adds mediator-based claims beyond the cited passage. Missing/wrong: Answer [4] cites S4 from a different document (Annual Report 2022.pdf) that is not part of the Fraud.pdf case, and the mediator's conclusion in [3] is attributed to S2 which is Fraud.pdf but the claim about 'the Mediator' is only partly in the passage. The answer's core reasons (username/password disclosed to third party, customer bears all consequences) are correct, but the passage's point that the bank cannot prevent all fraud and the warning to customers is omitted; also the claim about 'missed benefits' and causation elements is not from the Fraud case.

### january-2025-b19c73-c2-hy — incorrect (retrieval)

- Document: January 2025.pdf; evidence rank (hybrid): –; source document rank: –
- Question: 2025 թվականի հունվարին Ֆինանսական համակարգի միջնորդի կողմից կարգավորված պահանջագրերի արդյունքում հաճախորդներին ընդամենը որքան գումար է փոխհատուցվել?
- Answer: 2025 թվականի հունվար-մարտ ամիսներին Ֆինանսական համակարգի միջնորդը քննել և կարգավորել է 1,706 պահանջագիր, որի արդյունքում հաճախորդներին փոխհատուցվել է 102,461,170 ՀՀ դրամ։
- Judge: The system answered with the January-March quarterly totals (1,706 claims, 102,461,170 AMD) rather than the January 2025 figures in the source passage, so the key facts are wrong for the question asked, though the cited excerpt does support its own claim. Missing/wrong: The answer uses Q1 (January-March) data from a different document (1-st qrt 2025) instead of the January 2025 figures: 487 claims and 25,155,756 AMD compensated. The question asks specifically about January 2025.

### july-2025-8c22e0-c2-hy — false_abstention (retrieval)

- Document: July 2025.pdf; evidence rank (hybrid): –; source document rank: 4
- Question: 2025 թվականի հուլիսին Ֆինանսական համակարգի միջնորդի միջոցով հաճախորդներին ընդամենը որքա՞ն գումար է փոխհատուցվել:
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### june-2022-691430-c4-hy — false_abstention (retrieval)

- Document: June 2022.pdf; evidence rank (hybrid): 13; source document rank: 3
- Question: 2022 թվականի հունիսին սպառողների բողոքների հիման վրա Ֆինանսական համակարգի միջնորդին քանի՞ հայց է ներկայացվել:
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### law-on-funded-pensions-b03a91-c37-hy — false_abstention (generation)

- Document: Law on Funded Pensions.pdf; evidence rank (hybrid): 8; source document rank: 1
- Question: Ֆինանսավորվող կենսաթոշակների մասին օրենքի համաձայն, ում հաշվից է անձնակազմի ռեգիստրը փոխանցում պարտադիր ֆինանսավորված վճարումները ակտիվների կառավարչի հաշվին:
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### march-2023-cd8719-c3-hy — false_abstention (retrieval)

- Document: MARCH 2023.pdf; evidence rank (hybrid): 12; source document rank: 11
- Question: 2023 թվականի մարտին Ֆինանսական համակարգի միջնորդը հաճախորդներին ընդամենը որքա՞ն փոխհատուցում է վճարել:
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### march-2026-25d83c-c2-hy — false_abstention (generation)

- Document: March 2026.pdf; evidence rank (hybrid): 4; source document rank: 4
- Question: 2026 թվականի մարտին Ֆինանսական համակարգի միջնորդի գրասենյակի վարույթում լուծված դիմումների արդյունքում ընդամենը որքա՞ն փոխհատուցում է ստացել հաճախորդները:
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### november-2022-cbcbf5-c4-hy — false_abstention (generation)

- Document: November 2022.pdf; evidence rank (hybrid): 5; source document rank: 1
- Question: Ֆինանսական համակարգի միջնորդի 2022 թվականի նոյեմբերի statistic-ով քանի՞ հայտարարագիր է քննվել և որքա՞ն գումար է վճարվել հաճախորդներին:
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### november-2024-e4c236-c3-hy — false_abstention (generation)

- Document: November 2024.pdf; evidence rank (hybrid): 7; source document rank: 1
- Question: 2024 թվականի նոյեմբերին Ֆինանսական համակարգի միջնորդի կարգավորված պահանջներով ընդհանուր ինչ գումար է հատուցվել հաճախորդներին:
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### october-2023-62494a-c2-hy — false_abstention (retrieval)

- Document: October 2023.pdf; evidence rank (hybrid): 11; source document rank: 10
- Question: Ֆինանսական համակարգի միջնորդի 2023 թվականի հոկտեմբերի վիճակագրության համաձայն, սեպտեմբերին քանի՞ հայտարարություն է քննվել և կարգավորվել, և հաճախորդներին ընդամենը որքա՞ն գումար է հատուցվել:
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### october-2025-1-7a65a0-c2-hy — false_abstention (retrieval)

- Document: October 2025 (1).pdf; evidence rank (hybrid): 18; source document rank: 1
- Question: 2025 թվականի հոկտեմբերին Ֆինանսական համակարգի միջնորդի կողմից քննված և կարգավորված պահանջների արդյունքում հաճախորդներին ընդհանուր որքան գումար է փոխհատուցվել:
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### regression-34fe55-c3-hy — partially_correct (retrieval)

- Document: Regression.pdf; evidence rank (hybrid): 12; source document rank: 3
- Question: Ֆինանսական ombudsman-ի միջնորդի որոշմամբ, ընկերությանը պատահարի մասին ծանուցումը որքան ժամկետում պետք էր կատարվեր՞ և արդյո՞ք այն կատարվել էր նշված ժամկետում։
- Answer: Ֆինանսական միջնորդի որոշմամբ՝ ընկերությանը պատահարի մասին ծանուցումը պետք է կատարվեր պատահարից 40 րոպեի ընթացքում, սկսած այն պահից, երբ ապահովագրված կամ մեքենան օրինական կերպով պահող անձը տեղյակ է դարձել պատահարի մասին։ Մեկ դեպքում (S2) միջնորդը որոշել է, որ հաճախորդը տեղյակ է եղել պատահարի մասին 2022 թ. մարտի 25-ին՝ ժամը 17:15-ին, և ծանուցումը կատարվել է նույն օրը՝ 40 րոպեանոց ժամկետի շրջանակներում։ Մյուս դեպքում (S3) ընկերությունը նշել է, որ պատահարը տեղի է ունեցել 2024 թ. հոկտեմբերի 11-ին՝ ժամը 10:40-ին, իսկ ընկերությունը տեղյակ է եղել միայն ժամը 12:40-ին, ինչը խախտում էր օրենքով սահմանված 
- Judge: The system correctly states the 40-minute deadline, but it fails to directly answer whether notification occurred on time in the cited Mediator decision, which the passage says was late; it also draws on other documents, and the claim that the 2024 incident was a violation is only from the company's objection, not the mediator's finding. Missing/wrong: The system does not answer the question about the specific case in the Regression.pdf decision: the passage states the notification was made beyond the prescribed 40-minute timeframe and the customer failed to prove an exception. Instead the system cites other, unrelated cases (case study 10, Annual Report 2022, and a 2024 objection) and gives general rules, and it never clearly states that notification was not made within the deadline in the referenced decision.

### case-study-10-f055a4-c4-hy — false_abstention (generation)

- Document: case study 10.pdf; evidence rank (hybrid): 1; source document rank: 1
- Question: Միջնորդի որոշման համաձայն, ո՞ր ամսաթվին Հաճախորդն իմացել է ավտոմեքենայի վթարի մասին և ի՞նչ գումար է ենթակա վճարման իր պահանջով։
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### claim-lodged-against-a-bank-in-connectio-90623d-c2-hy — partially_correct (generation)

- Document: claim lodged against a bank in connection with annulment of a payment order.pdf; evidence rank (hybrid): 1; source document rank: 1
- Question: Ինչ պատասխան ստացավ բանկը սպառողի հանձնարարագրի հիմամբ փոխանցումը չեղարկելու խնդրանքի վերաբերյալ 2010 թվականի սեպտեմբերի 9-ին Նյու Յորքի թղթակցող բանկից։
- Answer: 2010 թվականի սեպտեմբերի 9-ին բանկը սպառողի խնդրանքի վերաբերյալ պատասխան ստացավ Նյու Յորքի թղթակցող բանկից (Standard Chartered Bank of New York), որտեղ նշվում էր, որ օգտվողի բանկը 2010 թվականի սեպտեմբերի 1-ին կատարել է վճարումը, և օգտվողը հրաժարվել է վերադարձնել գումարը։ Պատասխանում նաև խորհուրդ էր տրվում ստացողին (բանկին) անձամբ կապ հաստատել օգտվողի հետ։
- Judge: The system correctly reports the Standard Chartered Bank of New York reply, the 01/09/2010 payment and the beneficiary's refusal to return funds, but wrongly states that the advice was addressed to the recipient bank instead of advising the sender to contact the beneficiary personally. Missing/wrong: The system says the payment was made on 2010 September 1, which matches 01/09/2010 in the passage but is a date-format interpretation; it also says 'the client' is 'օգտվող' and that advice was given to 'ստացողին (բանկին)', wrongly identifying the recipient as the bank rather than the sender (ուղարկող) being advised to contact the beneficiary. The answer also omits that the beneficiary refused to return the money in a clear way is included, but misidentifies who was advised.

### claim-lodged-against-an-insurance-compan-37c5ae-c1-hy — false_abstention (retrieval)

- Document: claim lodged against an insurance company in connection with insurance indemnification.pdf; evidence rank (hybrid): 13; source document rank: 3
- Question: Ո՞ր կառավարության որոշմամբ է սահմանված ուղևորափոխադրումներ տաքսիով կազմակերպելու լիցենզավորման կարգը, որը ապահովագրական ընկերությունը նշել է իր մերժման հիմնավորման մեջ:
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### claim-lodged-against-an-insurance-compan-37c5ae-c5-hy — false_abstention (generation)

- Document: claim lodged against an insurance company in connection with insurance indemnification.pdf; evidence rank (hybrid): 3; source document rank: 13
- Question: Ըստ Քաղաքացիական օրենսգրքի 1003.1 հոդվածի 1-ին մասի 3-րդ կետի, ի՞նչ իրավունք ունի ապահովագրական ընկերությունը, եթե ապահովագրվածը երրորդ անձից փոխհատուցում է ստացել:
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### september-2022-062dd6-c3-hy — partially_correct (generation)

- Document: september-2022.pdf; evidence rank (hybrid): 2; source document rank: 2
- Question: 2022 թվականի սեպտեմբերին Ֆինանսական համակարգի միջնորդի գրասենյակը քանի բողոք է ստացել։
- Answer: 2022 թվականի սեպտեմբերին Ֆինանսական համակարգի միջնորդի գրասենյակը ստացել է 1,427 բողոք։
- Judge: The answer correctly gives the total of 1,427 complaints for September 2022 and is supported by the cited excerpt, but it leaves out the 1,228 breakdown that the reference answer includes as a key fact. Missing/wrong: The answer omits the second key fact that 1,228 of the complaints concerned financial services provided by financial organisations.

