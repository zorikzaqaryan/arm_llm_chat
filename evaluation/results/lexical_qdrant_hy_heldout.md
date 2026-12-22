# Q&A accuracy report

- Dataset: `qa_fsm_laws_v1.jsonl` (76 items: 75 answerable, 1 out-of-scope)
- Generator: `qwen/qwen3.5-35b-a3b`; judge: `anthropic/claude-haiku-5.5`; time: 2026-12-07T09:21:30+00:00
- Estimated cost (USD): 0.079

## Headline

| Metric | Value |
|---|---|
| accuracy | 0.673 |
| strict_accuracy | 0.627 |
| answered_rate | 0.747 |
| false_abstention_rate | 0.253 |
| correct_abstention_rate | 1.000 |
| faithful_rate | 0.893 |
| cites_source_document_rate | 0.964 |
| cites_evidence_rate | 0.946 |
| numeric_facts_rate | 0.868 |
| armenian_answer_rate | 1.000 |
| judge_language_good_rate | 0.982 |
| repair_rate | 0.000 |
| infrastructure_errors | 0 |

`accuracy` counts correct = 1, partially correct = 0.5, wrong or abstained = 0 over answerable items.

## Outcomes and failure stage

| Outcome | Count |
|---|---|
| correct | 47 |
| correct_abstention | 1 |
| false_abstention | 19 |
| incorrect | 2 |
| partially_correct | 7 |

Failure stage: `retrieval` = the evidence chunk was not in the hybrid top 10; `generation` = it was retrieved but the answer was wrong or abstained.

| Stage | Count |
|---|---|
| generation | 13 |
| retrieval | 15 |

## Retrieval (rank of the first chunk containing the expected evidence)

| Variant | target | R@1 | R@5 | R@10 | R@20 | MRR |
|---|---|---|---|---|---|---|
| dense | evidence | 0.427 | 0.680 | 0.787 | 0.907 | 0.541 |
| dense | document | 0.653 | 0.853 | 0.933 | 0.960 | 0.737 |
| lexical | evidence | 0.040 | 0.080 | 0.107 | 0.227 | 0.066 |
| lexical | document | 0.053 | 0.200 | 0.333 | 0.507 | 0.133 |
| hybrid | evidence | 0.373 | 0.640 | 0.787 | 0.907 | 0.493 |
| hybrid | document | 0.560 | 0.800 | 0.947 | 0.960 | 0.672 |

Latency per answer (s): p50 2.650, p95 5.290, max 6.270. Mean generator prompt: 3675 tokens.

## Breakdown

| language | n | accuracy | strict_accuracy | answered_rate | faithful_rate | hybrid_evidence_recall@10 |
|---|---|---|---|---|---|---|
| hy | 76 | 0.673 | 0.627 | 0.747 | 0.893 | 0.787 |

| category | n | accuracy | strict_accuracy | answered_rate | faithful_rate | hybrid_evidence_recall@10 |
|---|---|---|---|---|---|---|
| abstention | 1 | – | – | – | – | – |
| date | 2 | 0.500 | 0.500 | 0.500 | 0.000 | 1.000 |
| definition | 2 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| fact | 10 | 0.800 | 0.700 | 0.900 | 0.889 | 1.000 |
| number | 53 | 0.613 | 0.585 | 0.679 | 0.917 | 0.698 |
| procedure | 8 | 0.875 | 0.750 | 1.000 | 0.875 | 1.000 |

| knowledge base | n | accuracy | strict_accuracy | answered_rate | faithful_rate | hybrid_evidence_recall@10 |
|---|---|---|---|---|---|---|
| FSM-docs | 75 | 0.673 | 0.627 | 0.747 | 0.893 | 0.787 |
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
| December 2022.pdf | 1 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| December 2025.pdf | 1 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| January 2025.pdf | 1 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| July 2025.pdf | 1 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| June 2022.pdf | 1 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| Law on Funded Pensions.pdf | 1 | 0.000 | 0.000 | 0.000 | – | 1.000 |
| November 2022.pdf | 1 | 0.000 | 0.000 | 0.000 | – | 1.000 |
| November 2024.pdf | 1 | 0.000 | 0.000 | 0.000 | – | 1.000 |
| October 2023.pdf | 1 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| October 2025 (1).pdf | 1 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| case study 10.pdf | 1 | 0.000 | 0.000 | 0.000 | – | 1.000 |
| 3-rd-qrt-2022.pdf | 2 | 0.500 | 0.500 | 1.000 | 1.000 | 0.500 |
| Case Study 2.pdf | 1 | 0.500 | 0.000 | 1.000 | 0.000 | 1.000 |
| Case study 13.pdf | 1 | 0.500 | 0.000 | 1.000 | 1.000 | 1.000 |
| Customary business practice regarding pawnshops notifying in writing the pledgor before sale of collateral.pdf | 1 | 0.500 | 0.000 | 1.000 | 1.000 | 1.000 |
| FSM Law_07.08.24_eng.pdf | 1 | 0.500 | 0.000 | 1.000 | 0.000 | 1.000 |
| MARCH 2023.pdf | 2 | 0.500 | 0.500 | 0.500 | 0.000 | 0.500 |
| March 2022.pdf | 1 | 0.500 | 0.000 | 1.000 | 1.000 | 1.000 |

## Failed or partial items (28; first 40)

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
- Answer: 2022 թվականի հուլիս ամսին Ֆինանսական համակարգի միջնորդը հաճախորդներին ապահովել է 22,487,067 AMD փոխհատուցում՝ 402 հայցի դիտարկման և լուծման արդյունքում։ 2022 թվականի սեպտեմբեր ամսին Ֆինանսական համակարգի միջնորդը հաճախորդներին ապահովել է 24,848,812 AMD փոխհատուցում՝ 478 հայցի դիտարկման և լուծման արդյունքում։ Հուլիս և սեպտեմբեր ամիսների համար տրամադրված տվյալների հիման վրա՝ փոխհատուցման ընդհանուր գումարը կազմում է 47,335,879 AMD (22,487,067 + 24,848,812)։
- Judge: The cited excerpts support the July and September monthly figures, but the answer's total omits August and therefore does not match the passage's 70,577,545 AMD quarterly compensation figure. Missing/wrong: The system answered with the sum of monthly figures for July and September only (47,335,879 AMD) and omitted August; the question asks for the July–September total, which is 70,577,545 AMD as stated in the source passage.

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
- Answer: Ապրիլ-հունիս ամիսներին Ֆինանսական համակարգի միջնորդի գրասենյակը քննել և կարգավորել է 1,888 պահանջ, որի արդյունքում հաճախորդներին փոխհատուցվել է 139,403,521 AMD գումար։ Միայն հունիս ամսվա համար տվյալները ցույց են տալիս, որ քննվել և կարգավորվել է 679 պահանջ, և հաճախորդներին փոխհատուցվել է 47,620,645 AMD։
- Judge: The system ignored the April 2026 document and used a multi-month and June statistic instead, so the key facts 47,158,507 AMD and 702 claims are missing; its cited figures are supported by the excerpts but answer a different question. Missing/wrong: The question asks for April 2026 figures (702 claims, 47,158,507 AMD), but the system answered with April–June totals (1,888 claims, 139,403,521 AMD) and June-only figures, which are different periods.

### case-study-2-9df086-c4-hy — partially_correct (generation)

- Document: Case Study 2.pdf; evidence rank (hybrid): 1; source document rank: 1
- Question: Բանկը բողոքարկե՞լ է Միջնորդի որոշումը և ո՞ր փուլում է գործը այժմ:
- Answer: Միջնորդի որոշումը բողոքարկել են բանկերը մի քանի գործերում, օրինակ՝ Դեպք 2-ում, Դեպք 15-ում և Դեպք 2-ի կրկնության մեջ նշված դեպքում, որտեղ բանկը բողոքարկել է որոշումը, և գործի քննությունը ներկայումս ընթացքի մեջ է։ Մեկ այլ դեպքում (Դեպք 5), բանկը բողոքարկել է Միջնորդի որոշումը՝ դիմելով Երևանի առաջին ատյանի դատարան՝ որոշումը չեղարկելու համար, սակայն առաջին ատյանի դատարանը մերժել է բանկի դիմումը, և բանկը բողոք է ներկայացրել ատյանային դատարան, որտեղ քննությունը ներկայումս ընթացքի մեջ է։ Մյուս դեպքերում (Դեպք 4, Դեպք 7, Դեպք 8), բանկերը չեն բողոքարկել Միջնորդի որոշումները, և դրանք դարձել են պարտադիր
- Judge: The core fact (Bank challenged, examination ongoing) is correct and supported by the cited source, but the answer adds many other-case details, some of which are mislabeled, making it only partially correct and partially faithful to the question's scope. Missing/wrong: The system's main answer correctly states the Bank challenged the decision and the examination is ongoing, but it broadens the answer to other cases (Case 15, Case 5, Case 2 repeat) not asked about; Case 5 says the first-instance court rejected the bank's application and the appeal is pending, which is supported by S5 but beyond the question's scope. The claim that Case 4, 7, 8 banks did not challenge is supported by excerpts but is extra. The core answer about the document's case is correct, though the response buries it and mislabels the case as 'Դեպք 2 repeat'.

### case-study-13-65a9d7-c2-hy — partially_correct (generation)

- Document: Case study 13.pdf; evidence rank (hybrid): 1; source document rank: 1
- Question: Մեղքի աստիճանը որոշել հնարավոր չլինելու դեպքում, ինչպե՞ս է բաշխվում համատեղ վնաս պատճառած անձանց պատասխանատվությունը՝ ըստ Միջնորդի որոշման (Case study 13)։
- Answer: Եթե հնարավոր չէ որոշել համատեղ վնաս պատճառած անձանց մեղքի աստիճանը, ապա նրանց պատասխանատվությունը համարվում է հավասար։ Միջնորդը նշել է, որ երբ հնարավոր չէ հստակ առանձնացնել յուրաքանչյուր բախումից առաջացած վնասները, համարվում է, որ յուրաքանչյուր բախումից առաջացել է հավասար վնաս։
- Judge: The core fact that liability is assumed equal when fault degree cannot be determined is correctly stated and supported by S1. However, the answer pads it with a second, unrelated point about equal damage from separate collisions, which dilutes focus though it is supported by the cited excerpts. Missing/wrong: The system's first sentence correctly gives the equal-liability rule, but its second sentence drifts to the separate-collisions damage rule, which is a different provision; the answer also omits that liability is otherwise proportional to fault and that the persons bear joint and several liability to the injured party, though the question only asks about the equal split case.

### charter-212eb2-c7-hy — false_abstention (retrieval)

- Document: Charter.pdf; evidence rank (hybrid): –; source document rank: –
- Question: Ինչ չափի տարեկան մանդատորային վճար է սահմանված ապահովագրական միջնորդների համար Հիմնադրամի կանոնադրության համաձայն։
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### customary-business-practice-of-banks-con-215dc8-c1-hy — false_abstention (retrieval)

- Document: Customary business practice of banks concerning consecutive mortgage.pdf; evidence rank (hybrid): 12; source document rank: 6
- Question: Բանկերի սովորութային գործելակերպի մասին փաստաթղթում, հաջորդական հիփոթեքի համաձայնություն տալու դիմաց բանկի վարչության սահմանած վճարի առավելագույն գումարը և տոկոսը որքա՞ն են:
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### customary-business-practice-regarding-pa-d6ccdb-c1-hy — partially_correct (generation)

- Document: Customary business practice regarding pawnshops notifying in writing the pledgor before sale of collateral.pdf; evidence rank (hybrid): 3; source document rank: 3
- Question: Ինչ մեխանիզմ է նախատեսված գրավի առարկայի ուղղակի վաճառքի դեպքում, ըստ գրավատների դիրքորոշման՝ որը վերաբերում է Քաղաքացիական օրենսգրքի 249-րդ հոդվածի 2-րդ մասում նշված երկամսյա ժամկետին;
- Answer: Ըստ գրավատների դիրքորոշման՝ որոշ գրավատներ կարծում են, որ Քաղաքացիական օրենսգրքի 249-րդ հոդվածի 2-րդ մասում նշված երկամսյա ժամկետը չի կիրառվում գրավատների գրավի առարկաների վաճառքի դեպքում, և գրավատները պետք է իրականացնեն գույքի վաճառք՝ չհետևելով այդ կանոնին։ Գրավատները պնդում են, որ իրենց կառավարումը կատարվում է Քաղաքացիական օրենսգրքի 255-րդ հոդվածի 7-րդ մասով սահմանված պահանջների համաձայն, երբ գրավի առարկան վաճառվում է։ Սակայն, բանկերի և փաստաբանների բացատրությունների հիման վրա եզրակացվել է, որ գրավատների համար գործում է 255-րդ հոդվածի 7-րդ մասի հատուկ դրույթը, որը սահմանում է, որ եթե վարկը չ
- Judge: The answer correctly reports that some pawnshops reject the two-month rule of Article 249(2) and invoke Article 255(7), and the added conclusion is supported by excerpt S5. However, it leaves out the customary-practice basis that the question and reference answer centre on. Missing/wrong: The answer omits that pawnshops base their position on customary business practice (սովորութային գործարար պրակտիկա), which is the core mechanism the reference answer identifies. It also presents the Office's later conclusion (that Article 255(7) requires public auction) alongside the pawnshops' view, which blurs the question's focus on the pawnshops' position.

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
- Answer: Եթե հայցը ներկայացնում է հաճախորդի ներկայացուցիչը, հայցին պետք է կցվի ներկայացուցչի լիազորությունները հաստատող լիազորագրի պատճենը։ Ըստ 2024 թվականի օգոստոսի 7-ի օրենքի տարբերակի, կցվում է նաև ներկայացուցչի ինքնությունը հաստատող անձնագրի պատճենը։
- Judge: The answer correctly identifies both required documents (procuration and representative's identity document copy) matching the reference, but its citations conflict: the S2 excerpt lacks the identity document requirement, and the version labelling is not clearly supported by the cited excerpts. Missing/wrong: The system omits that the procuration must be duly issued (in the prescribed manner) and says only 'copy of procuration' under S2; it also attributes the identity document requirement to a different version of the law ('2024 թվականի օգոստոսի 7-ի օրենքի տարբերակի') while the cited S2 excerpt (the version it cites first) lacks the identity document requirement, so the claim that the identity document copy must be attached is supported only by S3 and its version attribution is unverified against S2.

### january-2025-b19c73-c2-hy — false_abstention (retrieval)

- Document: January 2025.pdf; evidence rank (hybrid): –; source document rank: –
- Question: 2025 թվականի հունվարին Ֆինանսական համակարգի միջնորդի կողմից կարգավորված պահանջագրերի արդյունքում հաճախորդներին ընդամենը որքան գումար է փոխհատուցվել?
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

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

### march-2022-0d202e-c3-hy — partially_correct (generation)

- Document: March 2022.pdf; evidence rank (hybrid): 1; source document rank: 1
- Question: Ո՞րքան բողոք է ստացել Ֆինանսական համակարգի միջնորդի գրասենյակը 2022 թվականի մարտ ամսին:
- Answer: 2022 թվականի մարտ ամսին Ֆինանսական համակարգի միջնորդի գրասենյակը ստացել է 1,081 բողոք։
- Judge: The system correctly states the total of 1,081 complaints in March 2022, supported by the cited excerpt, but omits the essential 1,037 figure about financial services, which the reference answer includes. Missing/wrong: Պատասխանից բացակայում է, որ 1,081 բողոքից 1,037-ը ֆինանսական ծառայությունների մասին էր (key fact 1,037).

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
- Answer: Ֆինանսական միջնորդի որոշմամբ՝ ընկերությանը պատահարի մասին ծանուցումը պետք է կատարվեր 40 րոպեվա ընթացքում՝ պատահարի մասին տեղեկանալու պահից սկսած։ Ըստ S2 աղբյուրի՝ կոնկրետ դեպքում (պատահարը տեղի է ունեցել 17.03.2022-ին, բայց ծանուցումը կատարվել է 25.03.2022-ին) միջնորդը որոշել է, որ ծանուցման ժամկետը սկսել է հաշվարկվել 25.03.2022-ի ժամը 17:15-ին, երբ հաճախորդը տեղեկացել է պատահարի մասին, և հաճախորդը ծանուցումը կատարել է նշված 40 րոպեվա ընթացքում։ Սակայն S3 աղբյուրում նշված է մեկ այլ դեպք, որտեղ պատահարը տեղի է ունեցել 2024 թ. հոկտեմբերի 11-ին ժամը 10:40-ին, իսկ ընկերությունը ծանուցվել է միայն ժ
- Judge: The 40-minute deadline is right and the late notification appears in S3, but the answer is muddled and misattributes the question's case, relying on S2 from an unrelated decision. The S3 'another case' framing is not supported by the cited excerpts. Missing/wrong: The system correctly gives the 40-minute deadline but never clearly states that, in the case under review, notification was late. It wrongly presents the 2022 case from S2 (notified on time) as the main answer and treats the October 2024 incident in S3, which is the case the question concerns, as 'another case'.

### case-study-10-f055a4-c4-hy — false_abstention (generation)

- Document: case study 10.pdf; evidence rank (hybrid): 1; source document rank: 1
- Question: Միջնորդի որոշման համաձայն, ո՞ր ամսաթվին Հաճախորդն իմացել է ավտոմեքենայի վթարի մասին և ի՞նչ գումար է ենթակա վճարման իր պահանջով։
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### claim-lodged-against-an-insurance-compan-37c5ae-c1-hy — false_abstention (retrieval)

- Document: claim lodged against an insurance company in connection with insurance indemnification.pdf; evidence rank (hybrid): 13; source document rank: 3
- Question: Ո՞ր կառավարության որոշմամբ է սահմանված ուղևորափոխադրումներ տաքսիով կազմակերպելու լիցենզավորման կարգը, որը ապահովագրական ընկերությունը նշել է իր մերժման հիմնավորման մեջ:
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### september-2022-062dd6-c3-hy — partially_correct (generation)

- Document: september-2022.pdf; evidence rank (hybrid): 2; source document rank: 2
- Question: 2022 թվականի սեպտեմբերին Ֆինանսական համակարգի միջնորդի գրասենյակը քանի բողոք է ստացել։
- Answer: 2022 թվականի սեպտեմբերին Ֆինանսական համակարգի միջնորդի գրասենյակը ստացել է 1,427 բողոք։
- Judge: The total of 1,427 is correct and supported by the cited excerpt, but the answer is incomplete relative to the reference's breakdown of 1,228 financial-service complaints. Missing/wrong: Answer gives only the total 1,427 complaints; it omits that 1,228 of them concerned financial services provided by financial organisations, which the reference answer includes.

