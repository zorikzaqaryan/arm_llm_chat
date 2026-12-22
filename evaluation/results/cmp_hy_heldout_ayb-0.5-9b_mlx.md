# Q&A accuracy report

- Dataset: `qa_fsm_laws_v1.jsonl` (76 items: 75 answerable, 1 out-of-scope)
- Generator: `/Users/zorikzakaryan/Documents/PROJECTS/ARMENIAN_LLM_CHAT/.cache/ayb-0.5-9b`; judge: `anthropic/claude-haiku-5.5`; time: 2026-12-16T11:19:31+00:00
- Estimated cost (USD): –

## Headline

| Metric | Value |
|---|---|
| accuracy | 0.700 |
| strict_accuracy | 0.680 |
| answered_rate | 0.960 |
| false_abstention_rate | 0.040 |
| correct_abstention_rate | 1.000 |
| faithful_rate | 0.667 |
| cites_source_document_rate | 0.847 |
| cites_evidence_rate | 0.750 |
| numeric_facts_rate | 0.679 |
| armenian_answer_rate | 0.875 |
| judge_language_good_rate | 0.903 |
| repair_rate | 0.000 |
| infrastructure_errors | 0 |

`accuracy` counts correct = 1, partially correct = 0.5, wrong or abstained = 0 over answerable items.

## Outcomes and failure stage

| Outcome | Count |
|---|---|
| correct | 51 |
| correct_abstention | 1 |
| false_abstention | 3 |
| incorrect | 18 |
| partially_correct | 3 |

Failure stage: `retrieval` = the evidence chunk was not in the hybrid top 10; `generation` = it was retrieved but the answer was wrong or abstained.

| Stage | Count |
|---|---|
| generation | 10 |
| retrieval | 14 |

## Retrieval (rank of the first chunk containing the expected evidence)

| Variant | target | R@1 | R@5 | R@10 | R@20 | MRR |
|---|---|---|---|---|---|---|
| dense | evidence | 0.427 | 0.680 | 0.787 | 0.907 | 0.541 |
| dense | document | 0.653 | 0.853 | 0.933 | 0.960 | 0.737 |
| lexical | evidence | 0.040 | 0.080 | 0.107 | 0.227 | 0.066 |
| lexical | document | 0.067 | 0.213 | 0.333 | 0.507 | 0.140 |
| hybrid | evidence | 0.387 | 0.640 | 0.787 | 0.907 | 0.500 |
| hybrid | document | 0.560 | 0.800 | 0.947 | 0.960 | 0.672 |

Latency per answer (s): p50 11.090, p95 24.900, max 73.110. Mean generator prompt: 2790 tokens.

## Breakdown

| language | n | accuracy | strict_accuracy | answered_rate | faithful_rate | hybrid_evidence_recall@10 |
|---|---|---|---|---|---|---|
| hy | 76 | 0.700 | 0.680 | 0.960 | 0.667 | 0.787 |

| category | n | accuracy | strict_accuracy | answered_rate | faithful_rate | hybrid_evidence_recall@10 |
|---|---|---|---|---|---|---|
| abstention | 1 | – | – | – | – | – |
| date | 2 | 1.000 | 1.000 | 1.000 | 0.500 | 1.000 |
| definition | 2 | 1.000 | 1.000 | 1.000 | 0.500 | 1.000 |
| fact | 10 | 0.700 | 0.600 | 1.000 | 0.400 | 1.000 |
| number | 53 | 0.642 | 0.642 | 0.943 | 0.700 | 0.698 |
| procedure | 8 | 0.938 | 0.875 | 1.000 | 0.875 | 1.000 |

| knowledge base | n | accuracy | strict_accuracy | answered_rate | faithful_rate | hybrid_evidence_recall@10 |
|---|---|---|---|---|---|---|
| FSM-docs | 75 | 0.700 | 0.680 | 0.960 | 0.667 | 0.787 |
| FSM-docs, Օրենքներ | 1 | – | – | – | – | – |

## Weakest documents (lowest accuracy first)

| document | n | accuracy | strict_accuracy | answered_rate | faithful_rate | hybrid_evidence_recall@10 |
|---|---|---|---|---|---|---|
| 1st quarter.pdf | 1 | 0.000 | 0.000 | 1.000 | 0.000 | 1.000 |
| April 2021.pdf | 1 | 0.000 | 0.000 | 1.000 | 0.000 | 1.000 |
| April 2024.pdf | 1 | 0.000 | 0.000 | 1.000 | 0.000 | 0.000 |
| April 2026.pdf | 1 | 0.000 | 0.000 | 1.000 | 1.000 | 0.000 |
| Case study 14.pdf | 1 | 0.000 | 0.000 | 1.000 | 0.000 | 1.000 |
| Case study 8.pdf | 1 | 0.000 | 0.000 | 1.000 | 1.000 | 1.000 |
| Customary business practice of banks concerning consecutive mortgage.pdf | 1 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| December 2022.pdf | 1 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| December 2025.pdf | 1 | 0.000 | 0.000 | 1.000 | 0.000 | 0.000 |
| January 2025.pdf | 1 | 0.000 | 0.000 | 1.000 | 0.000 | 0.000 |
| July 2025.pdf | 1 | 0.000 | 0.000 | 1.000 | 1.000 | 0.000 |
| June 2022.pdf | 1 | 0.000 | 0.000 | 1.000 | 0.000 | 0.000 |
| Law on Funded Pensions.pdf | 1 | 0.000 | 0.000 | 1.000 | 0.000 | 1.000 |
| November 2022.pdf | 1 | 0.000 | 0.000 | 1.000 | 0.000 | 1.000 |
| November 2024.pdf | 1 | 0.000 | 0.000 | 1.000 | 1.000 | 1.000 |
| October 2023.pdf | 1 | 0.000 | 0.000 | 1.000 | 0.000 | 0.000 |
| October 2025 (1).pdf | 1 | 0.000 | 0.000 | 1.000 | 1.000 | 0.000 |
| Regression.pdf | 1 | 0.000 | 0.000 | 1.000 | 0.000 | 0.000 |
| claim lodged against an insurance company in connection with insurance indemnification.pdf | 2 | 0.250 | 0.000 | 0.500 | 0.000 | 0.500 |
| 3-rd-qrt-2022.pdf | 2 | 0.500 | 0.500 | 1.000 | 0.500 | 0.500 |
| Customary business practice regarding pawnshops notifying in writing the pledgor before sale of collateral.pdf | 1 | 0.500 | 0.000 | 1.000 | 0.000 | 1.000 |
| Fraud.pdf | 1 | 0.500 | 0.000 | 1.000 | 0.000 | 1.000 |
| MARCH 2023.pdf | 2 | 0.500 | 0.500 | 1.000 | 0.500 | 0.500 |
| 1 (1).pdf | 1 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| 3-nd qrt 2025.pdf | 1 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |

## Failed or partial items (24; first 40)

### 1st-quarter-fd51d7-c4-hy — incorrect (generation)

- Document: 1st quarter.pdf; evidence rank (hybrid): 6; source document rank: 6
- Question: Ֆինանսական համակարգի միջնորդի կողմից 2022 թվականի հունվար-մարտ ամիսներին քննված և կարգավորված հայտարարությունների ընդհանուր քանակը որքա՞ն է և հաճախորդներին ինչ գումար է փոխհատուցվել։
- Answer: 2022 թվականի հունվար-մարտ ամիսներին Ֆինանսական համակարգի միջնորդի կողմից քննվել և կարգավորվել է 1,593 հայտարարություն։ Այդ հայտարարությունների շրջանակներում հաճախորդներին փոխհատուցվել է ընդհանուր 85,281,849 AMD գումար։
- Judge: The answer uses figures from the 2023 quarterly report rather than the 2022 Q1 passage, so both the claim count and compensation amount are wrong. The Armenian is fluent, but the cited excerpt does not support the 2022 answer. Missing/wrong: The system gave 1,593 claims and 85,281,849 AMD, taken from a JANUARY-MARCH 2023 document. The passage (1st quarter, 2022) states 1,526 claims and 80,445,421 AMD. Both figures are wrong for the 2022 period asked about.

### 3-rd-qrt-2022-b6f7f2-c4-hy — incorrect (retrieval)

- Document: 3-rd-qrt-2022.pdf; evidence rank (hybrid): –; source document rank: –
- Question: 2022 թվականի հուլիս-սեպտեմբեր ամիսներին Ֆինանսական համակարգի միջնորդը քանի AMD փոխհատուցում է ապահովել հաճախորդներին հայցերի գծով:
- Answer: 2022 թվականի հուլիս-սեպտեմբեր ամիսներին Ֆինանսական համակարգի միջնորդը հայցերի գծով հաճախորդներին ապահովել է 90,317,946 AMD փոխհատուցում:
- Judge: The source passage explicitly states the customers were compensated 70,577,545 AMD for July-September, but the system gave a different figure (90,317,946 AMD) that is not supported by the cited excerpts, which come from other reporting periods. Missing/wrong: The correct amount from the 3rd quarter 2022 passage is 70,577,545 AMD; the system answered 90,317,946 AMD, which is not stated in the passage. It also cited sources from other periods (July 2022, September 2023, 2024 reports) rather than the 3rd quarter 2022 document.

### april-2021-d9b185-c1-hy — incorrect (generation)

- Document: April 2021.pdf; evidence rank (hybrid): 6; source document rank: 6
- Question: 2021 թվականի ապրիլին ապահովագրական ընկերությունների դեմ ներկայացված պահանջներից քանիսն էին վերաբերում ՄՏՊԼԻ ապահովագրությանը՝ ըստ Ֆինանսական համակարգի միջնորդի ամփոփագրի?
- Answer: Ըստ Ֆինանսական համակարգի միջնորդի ապրիլ 2021 թվականի ամփոփագրի՝ ապահովագրական ընկերությունների դեմ ներկայացված պահանջներից ՄՏՊԼԻ ապահովագրությանը վերաբերում էին 328 պահանջ: Նույն աղբյուրի համաձայն՝ ՄՏՊԼԻ ապահովագրությանը վերաբերող պահանջների արդյունքները հետևյալն էին՝ բավարարված հաշտեցման միջոցով՝ 259, բավարարված պարտադիր որոշմամբ՝ 32, բավարարված՝ 9, մերժված՝ 227, պահանջի քննությունը կասեցված՝ 37, պահանջի քննությունը մերժված՝ 11:
- Judge: The system cited the April 2021 excerpt for the total but gave 328, a figure that appears only in the May 2021 document, and its outcome breakdown likewise comes from May 2021, so it contradicts the April source passage. Missing/wrong: The correct figure is 387 MTPLI claims in April 2021 (from the April 2021 passage). The system answered 328, which is the May 2021 figure from a different document (S2), and it also used May 2021 outcome numbers instead of April's.

### april-2024-40d6b2-c3-hy — incorrect (retrieval)

- Document: April 2024.pdf; evidence rank (hybrid): –; source document rank: 1
- Question: Ֆինանսական համակարգի միջնորդի գրասենյակը 2024 թվականի ապրիլին քանի հայտարարություն է քննարկել և կարգավորել, և ինչ գումար է հաճախորդներին փոխհատուցվել:
- Answer: Ֆինանսական համակարգի միջնորդի գրասենյակը 2024 թվականի ապրիլին քննարկել և կարգավորել է 1,501 հայտարարություն: Հաճախորդներին փոխհատուցվել է 94,283,951 ՀՀ դրամ:
- Judge: The answer uses figures from a different reporting period (Q4) and misattributes them to April 2024; the April passage states 551 settled claims and 27,727,938 AMD compensation, and the cited excerpts for April do not contain these numbers. Missing/wrong: The system gave 1,501 claims and 94,283,951 AMD, which are the October-December 2024 figures from the 4th quarter document (S5). The correct April 2024 figures from the cited source passage are 551 claims and 27,727,938 AMD. The system's cited excerpts S1-S4 and S6-S8 contain no such statistics, only a generic sentence.

### april-2026-83a953-c3-hy — incorrect (retrieval)

- Document: April 2026.pdf; evidence rank (hybrid): 15; source document rank: 2
- Question: Ապրիլ 2026-ի վիճակագրության համաձայն, Ֆինանսական համակարգի միջնորդի գրասենյակում քննված և կարգավորված պահանջների արդյունքում հաճախորդներին ընդամենը որքա՞ն գումար է փոխհատուցվել:
- Answer: Ապրիլ 2026-ի վիճակագրության համաձայն, Ֆինանսական համակարգի միջնորդի գրասենյակում քննված և կարգավորված պահանջների արդյունքում հաճախորդներին ընդամենը 139,403,521 AMD է փոխհատուցվել:
- Judge: The system cited a quarterly April-June document rather than the April-specific source, so the compensation amount is wrong for the question asked about April 2026; the answer is supported by its cited excerpt but answers a different period. Missing/wrong: The answer gives 139,403,521 AMD (from the April-June 2026 quarterly table of a different file, 1,888 claims) instead of the April 2026 figure of 47,158,507 AMD from 702 claim statements in the 'April 2026.pdf' source.

### case-study-14-5b3684-c7-hy — incorrect (generation)

- Document: Case study 14.pdf; evidence rank (hybrid): 1; source document rank: 1
- Question: Միջնորդը բավարարե՞լ է հաճախորդի պահանջը՝ վերադարձնել Երևան–Գյոթեբորգ–Երևան ավիատոմսի արժեքը՝ 375,000 ՀՀ դրամ, և ինչու՞:
- Answer: Միջնորդը բավարարել է հաճախորդի պահանջը՝ վերադարձնել Երևան–Գյոթեբորգ–Երևան ավիատոմսի արժեքը՝ 375,000 ՀՀ դրամ։ Միջնորդը գտել է, որ հաճախորդի պահանջի այս մասի համար հիմք չկա, քանի որ ընկերության անօրինական արարքի և այդ ծախսի միջև պատճառական կապ չկա։
- Judge: The first sentence wrongly states the demand was granted, contradicting the passage and the second sentence, while the second sentence correctly gives the causal-link reason. Missing/wrong: The system answer says the Mediator granted the demand for the AMD 375,000 air ticket refund ([1]), which contradicts the passage; it then contradicts itself in [2] by saying there is no causal link. The correct answer is that the Mediator rejected this part of the demand because there was no causal link between the unlawful conduct and the expense.

### case-study-8-8ee5f1-c1-hy — incorrect (generation)

- Document: Case study 8.pdf; evidence rank (hybrid): 1; source document rank: 1
- Question: Ապահովագրության հաճախորդը ինչ գումարի վերադարձ է պահանջել ընկերությունից՝ BM դասի սխալ կիրառման պատճառով ավելցուկ ապահովագրավճարի համար;
- Answer: Հաճախորդը պահանջել է վերադարձնել ավելցուկ ապահովագրավճարը՝ սխալ կիրառված BM դասի պատճառով։ Սխալ կիրառման հետևանքով ապահովագրավճարը կազմել է 28,000 դրամ՝ ճիշտ 18,200 դրամի փոխարեն։ Միջնորդի որոշմամբ՝ ընկերությունը պետք է վերադարձնի ավելցուկ գումարը, որը կազմում է 9,800 դրամ։ Հաճախորդը համաձայնել է որոշման հետ, և ընկերությունը չի վիճարկել այն։ Ընկերությունը պետք է վերադարձնի հաճախորդին 9,800 դրամ՝ որպես ավելցուկ ապահովագրավճար։
- Judge: The question asks for the amount the customer requested, which the passage states as AMD 12,000, but the system answers with the mediator's 9,800 figure. Its cited claims are supported by the excerpts, and the Armenian is fluent. Missing/wrong: The system omits the amount the customer requested (AMD 12,000, stated in S1) and instead gives the mediator's calculated excess of AMD 9,800 as the refund amount.

### customary-business-practice-of-banks-con-215dc8-c1-hy — false_abstention (retrieval)

- Document: Customary business practice of banks concerning consecutive mortgage.pdf; evidence rank (hybrid): 12; source document rank: 6
- Question: Բանկերի սովորութային գործելակերպի մասին փաստաթղթում, հաջորդական հիփոթեքի համաձայնություն տալու դիմաց բանկի վարչության սահմանած վճարի առավելագույն գումարը և տոկոսը որքա՞ն են:
- Answer: Բանկերի սովորութային գործելակերպի մասին փաստաթղթում, հաջորդական հիփոթեքի համաձայնություն տալու դիմաց բանկի վարչության սահմանած վճարի առավելագույն գումարը և տոկոսը որքա՞ն են:

### customary-business-practice-regarding-pa-d6ccdb-c1-hy — partially_correct (generation)

- Document: Customary business practice regarding pawnshops notifying in writing the pledgor before sale of collateral.pdf; evidence rank (hybrid): 3; source document rank: 3
- Question: Ինչ մեխանիզմ է նախատեսված գրավի առարկայի ուղղակի վաճառքի դեպքում, ըստ գրավատների դիրքորոշման՝ որը վերաբերում է Քաղաքացիական օրենսգրքի 249-րդ հոդվածի 2-րդ մասում նշված երկամսյա ժամկետին;
- Answer: Գրավի առարկայի ուղղակի վաճառքի դեպքում մեխանիզմը նախատեսված է Քաղաքացիական օրենսգրքի 249-րդ հոդվածի 2-րդ մասով, որի համաձայն՝ գրավառուն պետք է գրավոր ծանուցի գրավատիրոջը գրավի առարկայի բռնագանձման մասին։ Գրավատների դիրքորոշման համաձայն՝ 249-րդ հոդվածի 2-րդ մասում նշված երկամսյա ժամկետը չի տարածվում գրավատների վրա, և նրանք կարող են գրավի առարկան իրացնել առանց այդ ժամկետին սպասելու։ Գրավատները հիմնվում են Քաղաքացիական օրենսգրքի 255-րդ հոդվածի 7-րդ մասի վրա, որը նախատեսում է գրավի առարկայի իրացման այլ եղանակներ։
- Judge: The answer correctly reports that pawnshops contend the two-month period in Article 249(2) does not apply and cite Article 255(7). However, it mischaracterizes Article 255(7) as providing alternative sale methods, when the cited source says it mandates public auction, and it does not mention the customary-practice basis. Missing/wrong: The answer omits that pawnshops ground their position in customary business practice (սովորութային գործարար պրակտիկա). It also misdescribes Article 255(7): the cited excerpt S5 says it requires sale through public auction, not that it provides 'other methods of sale' as the system claims.

### december-2022-363481-c2-hy — false_abstention (retrieval)

- Document: December 2022.pdf; evidence rank (hybrid): –; source document rank: 10
- Question: Ֆինանսական համակարգի միջնորդի մոտ 2022 թվականի դեկտեմբերին քանի պահանջագիր է քննվել և կարգավորվել, և հաճախորդներին ընդամենը որքան գումար է փոխհատուցվել?
- Answer: Մոդելը չկարողացավ ձևավորել աղբյուրներով հաստատված վավեր պատասխան։ Փորձեք վերաձևակերպել հարցը։

### december-2025-50475e-c3-hy — incorrect (retrieval)

- Document: December 2025.pdf; evidence rank (hybrid): –; source document rank: 1
- Question: Ինչքան գումար փոխհատուցվեց հաճախորդներին 2025 թվականի դեկտեմբերին Ֆինանսական համակարգի միջնորդի կողմից քննված և կարգավորված հայտերի արդյունքում?
- Answer: 2025 թվականի դեկտեմբերին Ֆինանսական համակարգի միջնորդի կողմից քննված և կարգավորված հայտերի արդյունքում հաճախորդներին փոխհատուցվել է 130,132,475 AMD:
- Judge: The question asks for December 2025 compensation, and the correct figure in the source passage is 50,753,436 AMD; the system instead cited a quarterly 4th-quarter document with a different total of 130,132,475 AMD and 1,727 claims. Missing/wrong: The answer gives 130,132,475 AMD, which is the Q4 (October-December) 2025 figure from a different document, and it ignores the December-specific figure of 50,753,436 AMD from the December 2025 passage.

### fraud-c18c90-c1-hy — partially_correct (generation)

- Document: Fraud.pdf; evidence rank (hybrid): 1; source document rank: 1
- Question: Ֆինանսական կազմակերպությունը ինչու՞ է մերժում հաճախորդի պահանջը մոբայլ բանկինգի խաբեության գործով և ինչ պայմանով է պատասխանատվությունը դնում հաճախորդի վրա՞:
- Answer: Ֆինանսական կազմակերպությունը մերժում է հաճախորդի պահանջը, քանի որ հաճախորդը խախտել է մոբայլ բանկինգի գաղտնաբառի և այլ տվյալների գաղտնիությունը։ S1 աղբյուրում նշված է, որ հաճախորդը պարտավոր էր խստորեն պահպանել այդ տվյալների գաղտնիությունը, և բանկը պատասխանատվություն չի կրում դրանց բացահայտման հետևանքով առաջացած վնասների համար։ Բացի այդ, բանկը նշում է, որ հաճախորդի պահանջն անհիմն է, քանի որ նա արդեն իսկ տեղեկացված էր հնարավոր ռիսկերի մասին։ S3 աղբյուրում նշված է, որ հաճախորդը գիտակցում էր, որ իր տվյալները կարող են օգտագործվել չարաշահմամբ, և ընդունում էր հնարավոր բացասական հետևանքները։ Միջնորդը ա
- Judge: The answer gets the general idea of credential disclosure right in point [1] but then fabricates or misattributes several bank arguments (prior risk awareness, insurance rules, notification duties) that are not supported by the cited excerpts for this bank's refusal, and uses unrelated documents as support. Missing/wrong: The system's core reason is wrong: the passage says the bank rejects the claim because the username and password were disclosed to a third party, and the customer assumes all negative consequences of such disclosure; the system instead says the customer violated confidentiality, which is only loosely related, and adds claims from S3, S5, S6, S7 that are not the reason for refusal in this case (S5 and S7 are from different cases, and S3 is the customer's claim, not a bank argument about prior awareness of risks). The condition (disclosure of credentials to third parties makes the customer bear all consequences) is only partly captured.

### january-2025-b19c73-c2-hy — incorrect (retrieval)

- Document: January 2025.pdf; evidence rank (hybrid): –; source document rank: –
- Question: 2025 թվականի հունվարին Ֆինանսական համակարգի միջնորդի կողմից կարգավորված պահանջագրերի արդյունքում հաճախորդներին ընդամենը որքան գումար է փոխհատուցվել?
- Answer: 2025 թվականի հունվարին Ֆինանսական համակարգի միջնորդի կողմից կարգավորված պահանջագրերի արդյունքում հաճախորդներին ընդամենը փոխհատուցվել է 102,461,170 AMD:
- Judge: The system used the Q1 2025 (January-March) cumulative figure from a different document rather than the January 2025 figure stated in the source passage, so the answer is wrong and not supported by the January source. Missing/wrong: The correct total is 25,155,756 AMD from 487 claims in January 2025 (per the January 2025 passage). The system instead gave 102,461,170 AMD, which is the January-March figure from a different quarterly document (1-st qrt 2025) covering 1,706 claims.

### july-2025-8c22e0-c2-hy — incorrect (retrieval)

- Document: July 2025.pdf; evidence rank (hybrid): –; source document rank: 4
- Question: 2025 թվականի հուլիսին Ֆինանսական համակարգի միջնորդի միջոցով հաճախորդներին ընդամենը որքա՞ն գումար է փոխհատուցվել:
- Answer: 2025 թվականի հուլիսին Ֆինանսական համակարգի միջնորդի միջոցով հաճախորդներին փոխհատուցվել է 34,570,894 AMD:
- Judge: The system cited the July 2024 document and reported its compensation amount, whereas the question asks about July 2025, where the passage states 50,643,194 AMD. The answer is internally supported by its excerpt but answers the wrong period. Missing/wrong: The system gave 34,570,894 AMD, which is the July 2024 figure from a different document; the correct July 2025 amount in the passage is 50,643,194 AMD.

### june-2022-691430-c4-hy — incorrect (retrieval)

- Document: June 2022.pdf; evidence rank (hybrid): 13; source document rank: 3
- Question: 2022 թվականի հունիսին սպառողների բողոքների հիման վրա Ֆինանսական համակարգի միջնորդին քանի՞ հայց է ներկայացվել:
- Answer: 2022 թվականի հունիսին սպառողների բողոքների հիման վրա Ֆինանսական համակարգի միջնորդին ներկայացվել է 519 հայց։
- Judge: The passage explicitly says 475 claims were submitted in June, but the system gave 519, a figure not found in the cited excerpt, which instead reports 522 settled claims. Missing/wrong: The correct number of claims submitted to the Financial System Mediator in June 2022 is 475, as stated in the passage. The system answered 519, which is not supported by the cited excerpt; 522 in the excerpt refers to claim statements reviewed and settled, not submitted.

### law-on-funded-pensions-b03a91-c37-hy — incorrect (generation)

- Document: Law on Funded Pensions.pdf; evidence rank (hybrid): 8; source document rank: 1
- Question: Ֆինանսավորվող կենսաթոշակների մասին օրենքի համաձայն, ում հաշվից է անձնակազմի ռեգիստրը փոխանցում պարտադիր ֆինանսավորված վճարումները ակտիվների կառավարչի հաշվին:
- Answer: Անձնակազմի ռեգիստրը պարտադիր ֆինանսավորված վճարումները փոխանցում է մասնակիցների հաշվին, այլ ոչ թե ակտիվների կառավարչի հաշվին:
- Judge: The passage explicitly states the register transfers mandatory funded contributions from its account opened with the Central Bank to the asset manager's account, but the system answer denies this and says the transfer is to participants' accounts, which the cited excerpt does not support. Missing/wrong: The system claims the register transfers payments to participants' accounts rather than to the asset manager's account, which contradicts the passage; the correct answer is that the transfer is made from its account opened with the Central Bank (Կենտրոնական բանկում բացված հաշվից). The cited excerpt S3 does not mention the source account at all.

### march-2023-cd8719-c3-hy — incorrect (retrieval)

- Document: MARCH 2023.pdf; evidence rank (hybrid): 12; source document rank: 11
- Question: 2023 թվականի մարտին Ֆինանսական համակարգի միջնորդը հաճախորդներին ընդամենը որքա՞ն փոխհատուցում է վճարել:
- Answer: 2023 թվականի մարտին Ֆինանսական համակարգի միջնորդը հաճախորդներին փոխհատուցել է 85,281,849 AMD:
- Judge: The system used the Q1 (January–March) cumulative figure instead of the March-only compensation amount stated in the MARCH 2023 passage, so the key fact is wrong and the cited excerpt does not support the March-specific claim. Missing/wrong: The answer gives 85,281,849 AMD, which is the January–March cumulative total from a different document. The correct March 2023 figure is 36,008,970 AMD (670 claims settled in March).

### november-2022-cbcbf5-c4-hy — incorrect (generation)

- Document: November 2022.pdf; evidence rank (hybrid): 5; source document rank: 1
- Question: Ֆինանսական համակարգի միջնորդի 2022 թվականի նոյեմբերի statistic-ով քանի՞ հայտարարագիր է քննվել և որքա՞ն գումար է վճարվել հաճախորդներին:
- Answer: November 2022-ին Ֆինանսական համակարգի միջնորդը ստացել է 1,664 բողոք, որոնցից 1,416-ը ֆինանսական կազմակերպությունների կողմից մատուցված ֆինանսական ծառայությունների վերաբերյալ բողոքներ էին։ Նոյեմբերին ֆինանսական կազմակերպությունների կողմից մատուցված ծառայությունների վերաբերյալ 1,416 պահանջներից 135-ը, համաձայն «Ֆինանսական համակարգի միջնորդի մասին» ՀՀ օրենքի, ենթակա չեն միջնորդի քննությանը։ Հիմնվելով կազմակերպությունների կողմից մատուցված ֆինանսական ծառայությունների վերաբերյալ հաճախորդների բողոքների վրա՝ նոյեմբերին Ֆինանսական համակարգի միջնորդին ներկայացվել է 516 պահանջ։ Սեպտեմբերին Ֆինանսական համա
- Judge: The question asks for November's examined claims and compensation, which the passage states as 551 and 42,701,228 AMD. The system answers with September data that is not in its cited excerpt, so the key answer is wrong and unsupported. Missing/wrong: The answer gives September 2022 figures (478 claims, 24,848,812 AMD) instead of the November 2022 figures (551 claims examined, 42,701,228 AMD). The September numbers do not appear in the cited S5 excerpt, and the November figures from S1 are never given.

### november-2024-e4c236-c3-hy — incorrect (generation)

- Document: November 2024.pdf; evidence rank (hybrid): 7; source document rank: 1
- Question: 2024 թվականի նոյեմբերին Ֆինանսական համակարգի միջնորդի կարգավորված պահանջներով ընդհանուր ինչ գումար է հատուցվել հաճախորդներին:
- Answer: 2024 թվականի նոյեմբերին Ֆինանսական համակարգի միջնորդի կարգավորված պահանջներով հաճախորդներին հատուցվել է 94,283,951 AMD ընդհանուր գումար:
- Judge: The system answered with a quarterly total from a different document covering October-December, not the November 2024 compensation amount of 138,518,832 AMD stated in the source passage. Missing/wrong: The correct total for November 2024 is 138,518,832 AMD from the November 2024 document; the system instead cited the Q4 2024 (October-December) report and gave 94,283,951 AMD, which is the quarterly figure, not November.

### october-2023-62494a-c2-hy — incorrect (retrieval)

- Document: October 2023.pdf; evidence rank (hybrid): 11; source document rank: 10
- Question: Ֆինանսական համակարգի միջնորդի 2023 թվականի հոկտեմբերի վիճակագրության համաձայն, սեպտեմբերին քանի՞ հայտարարություն է քննվել և կարգավորվել, և հաճախորդներին ընդամենը որքա՞ն գումար է հատուցվել:
- Answer: Սեպտեմբերին Ֆինանսական համակարգի միջնորդը քննել և կարգավորել է 446 հայտարարություն, որի արդյունքում հաճախորդներին հատուցվել է 41,192,874 AMD: Հոկտեմբերին Ֆինանսական համակարգի միջնորդը քննել և կարգավորել է 475 հայտարարություն, որի արդյունքում հաճախորդներին հատուցվել է 37,252,633 AMD:
- Judge: The system cited the wrong reporting periods and documents, and its figures (446, 41,192,874 AMD) do not match the October 2023 passage which states 456 claims and 32,890,223 AMD for September. Missing/wrong: The question asks for the September figures from the October 2023 document (456 statements, 32,890,223 AMD); the system instead gave 446 and 41,192,874 AMD from a September 2023 document, and 475 and 37,252,633 AMD for October from a 2022 document.

### october-2025-1-7a65a0-c2-hy — incorrect (retrieval)

- Document: October 2025 (1).pdf; evidence rank (hybrid): 18; source document rank: 1
- Question: 2025 թվականի հոկտեմբերին Ֆինանսական համակարգի միջնորդի կողմից քննված և կարգավորված պահանջների արդյունքում հաճախորդներին ընդհանուր որքան գումար է փոխհատուցվել:
- Answer: 2025 թվականի հոկտեմբերին Ֆինանսական համակարգի միջնորդի կողմից քննված և կարգավորված պահանջների արդյունքում հաճախորդներին ընդհանուր 130,132,475 AMD գումար է փոխհատուցվել:
- Judge: The system used the quarterly report instead of the October 2025 report, so the compensation amount is wrong for the question's October period, though the cited excerpt does support its own figure. Missing/wrong: The answer gives 130,132,475 AMD, which is the Q4 (October-December) 2025 figure from a different document (4-nd qrt 2025.pdf). The correct October 2025 figure from the cited October 2025 passage is 47,799,719 AMD.

### regression-34fe55-c3-hy — incorrect (retrieval)

- Document: Regression.pdf; evidence rank (hybrid): 12; source document rank: 3
- Question: Ֆինանսական ombudsman-ի միջնորդի որոշմամբ, ընկերությանը պատահարի մասին ծանուցումը որքան ժամկետում պետք էր կատարվեր՞ և արդյո՞ք այն կատարվել էր նշված ժամկետում։
- Answer: Միջնորդը նշեց, որ անձը, ով օրինականորեն տիրապետում է տրանսպորտային միջոցի, ապահովագրված պատահարի վայրում պարտավոր է կատարել որոշ գործողություններ, այդ թվում՝ ապահովագրական ընկերությանը տեղեկացնել պատահարի մասին։ Ավելին, ծանուցման պարտականությունը չկատարելու դեպքում Ընկերությունը ձեռք է բերում վնասը պատճառած անձի դեմ հետադարձ պահանջ ներկայացնելու իրավունք։ Միջնորդը շեշտեց, որ տվյալ դեպքում կիրառվում էր ապահովագրական ընկերությանը պատահարի մասին 40 րոպեի ընթացքում տեղեկացնելու կանոնը։ Ծանուցման ժամկետը սկսվում է այն պահից, երբ ապահովագրված անձը կամ տրանսպորտային միջոցը օրինականորեն տիրապետող այլ 
- Judge: The 40-minute deadline is correctly identified, but the answer omits the key finding that notification was late and asserts compliance based on a different case, contradicting the passage. Missing/wrong: The answer never clearly states that the notification was late (beyond the 40-minute period) and that the customer failed to prove an exception. Instead, paragraph [3] claims the customer met the 40-minute notification duty, citing an unrelated 2022 case (Annual Report 2022), which contradicts the source passage.

### claim-lodged-against-an-insurance-compan-37c5ae-c1-hy — false_abstention (retrieval)

- Document: claim lodged against an insurance company in connection with insurance indemnification.pdf; evidence rank (hybrid): 13; source document rank: 3
- Question: Ո՞ր կառավարության որոշմամբ է սահմանված ուղևորափոխադրումներ տաքսիով կազմակերպելու լիցենզավորման կարգը, որը ապահովագրական ընկերությունը նշել է իր մերժման հիմնավորման մեջ:
- Answer: Ուղևորափոխադրումներ տաքսիով կազմակերպելու լիցենզավորման կարգը նշված չէ տրամադրված փաստաթղթերում։

### claim-lodged-against-an-insurance-compan-37c5ae-c5-hy — partially_correct (generation)

- Document: claim lodged against an insurance company in connection with insurance indemnification.pdf; evidence rank (hybrid): 1; source document rank: 2
- Question: Ըստ Քաղաքացիական օրենսգրքի 1003.1 հոդվածի 1-ին մասի 3-րդ կետի, ի՞նչ իրավունք ունի ապահովագրական ընկերությունը, եթե ապահովագրվածը երրորդ անձից փոխհատուցում է ստացել:
- Answer: Ըստ Քաղաքացիական օրենսգրքի 1003.1 հոդվածի 1-ին մասի 3-րդ կետի՝ ապահովագրական ընկերությունը իրավունք ունի նվազեցնել կամ մերժել ապահովագրական հատուցման վճարումը, եթե ապահովագրական դեպքը տեղի է ունեցել ապահովագրվածի, ապահովագրողի կամ շահառուի դիտավորյալ գործողությունների հետևանքով։ Նույն հոդվածի 3-րդ մասի համաձայն՝ ապահովագրական ընկերությունը չի ազատվում ապահովագրական հատուցում վճարելու պարտականությունից, եթե ապահովագրվածը չի ապացուցում, որ ապահովագրական դեպքի տեղի ունենալու հարցում իր կողմից դիտավորություն չի եղել։ S2 աղբյուրում նշվում է, որ եթե ապահովագրվածը երրորդ անձից ստացել է փոխհատուցում, 
- Judge: The final point [3] correctly states the insurer may diminish or decline indemnification when the insured received compensation from a third party, matching the reference, but the answer adds unsupported and misattributed content from another document and a different article. Missing/wrong: The system's first point (sub-clause 3 relating to deliberate actions of policyholder/insurer/beneficiary) misattributes the condition; the correct point 3 condition is receiving indemnification from a third party responsible for the damage. The core right (diminish or decline payment) is stated only in point [3] and is correct, but point [1] wrongly attributes deliberate-action grounds to 1003.1(1)(3) based on S1, which is a different document about health insurance. Point [2] is from Article 1020 and not the asked provision.

