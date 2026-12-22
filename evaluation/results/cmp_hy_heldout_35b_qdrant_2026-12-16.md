# Q&A accuracy report

- Dataset: `qa_fsm_laws_v1.jsonl` (76 items: 75 answerable, 1 out-of-scope)
- Generator: `qwen/qwen3.5-35b-a3b`; judge: `anthropic/claude-haiku-5.5`; time: 2026-12-16T12:22:30+00:00
- Estimated cost (USD): 0.052

## Headline

| Metric | Value |
|---|---|
| accuracy | 0.627 |
| strict_accuracy | 0.560 |
| answered_rate | 0.760 |
| false_abstention_rate | 0.240 |
| correct_abstention_rate | 1.000 |
| faithful_rate | 0.807 |
| cites_source_document_rate | 0.912 |
| cites_evidence_rate | 0.895 |
| numeric_facts_rate | 0.846 |
| armenian_answer_rate | 1.000 |
| judge_language_good_rate | 0.930 |
| repair_rate | 0.000 |
| infrastructure_errors | 0 |

`accuracy` counts correct = 1, partially correct = 0.5, wrong or abstained = 0 over answerable items.

## Outcomes and failure stage

| Outcome | Count |
|---|---|
| correct | 42 |
| correct_abstention | 1 |
| false_abstention | 18 |
| incorrect | 5 |
| partially_correct | 10 |

Failure stage: `retrieval` = the evidence chunk was not in the hybrid top 10; `generation` = it was retrieved but the answer was wrong or abstained.

| Stage | Count |
|---|---|
| generation | 18 |
| retrieval | 15 |

## Retrieval (rank of the first chunk containing the expected evidence)

| Variant | target | R@1 | R@5 | R@10 | R@20 | MRR |
|---|---|---|---|---|---|---|
| dense | evidence | 0.427 | 0.680 | 0.787 | 0.907 | 0.541 |
| dense | document | 0.653 | 0.853 | 0.933 | 0.960 | 0.737 |
| lexical | evidence | 0.040 | 0.080 | 0.107 | 0.227 | 0.066 |
| lexical | document | 0.067 | 0.213 | 0.333 | 0.507 | 0.140 |
| hybrid | evidence | 0.387 | 0.640 | 0.787 | 0.907 | 0.500 |
| hybrid | document | 0.560 | 0.800 | 0.947 | 0.960 | 0.672 |

Latency per answer (s): p50 3.060, p95 6.080, max 7.220. Mean generator prompt: 3677 tokens.

## Breakdown

| language | n | accuracy | strict_accuracy | answered_rate | faithful_rate | hybrid_evidence_recall@10 |
|---|---|---|---|---|---|---|
| hy | 76 | 0.627 | 0.560 | 0.760 | 0.807 | 0.787 |

| category | n | accuracy | strict_accuracy | answered_rate | faithful_rate | hybrid_evidence_recall@10 |
|---|---|---|---|---|---|---|
| abstention | 1 | – | – | – | – | – |
| date | 2 | 0.250 | 0.000 | 0.500 | 0.000 | 1.000 |
| definition | 2 | 0.750 | 0.500 | 1.000 | 0.500 | 1.000 |
| fact | 10 | 0.750 | 0.600 | 0.900 | 0.667 | 1.000 |
| number | 53 | 0.575 | 0.547 | 0.698 | 0.865 | 0.698 |
| procedure | 8 | 0.875 | 0.750 | 1.000 | 0.875 | 1.000 |

| knowledge base | n | accuracy | strict_accuracy | answered_rate | faithful_rate | hybrid_evidence_recall@10 |
|---|---|---|---|---|---|---|
| FSM-docs | 75 | 0.627 | 0.560 | 0.760 | 0.807 | 0.787 |
| FSM-docs, Օրենքներ | 1 | – | – | – | – | – |

## Weakest documents (lowest accuracy first)

| document | n | accuracy | strict_accuracy | answered_rate | faithful_rate | hybrid_evidence_recall@10 |
|---|---|---|---|---|---|---|
| 1st quarter.pdf | 1 | 0.000 | 0.000 | 0.000 | – | 1.000 |
| 3-rd qrt 2024.pdf | 1 | 0.000 | 0.000 | 0.000 | – | 1.000 |
| April 2021.pdf | 1 | 0.000 | 0.000 | 1.000 | 0.000 | 1.000 |
| April 2024.pdf | 1 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| April 2026.pdf | 1 | 0.000 | 0.000 | 1.000 | 0.000 | 0.000 |
| Charter.pdf | 1 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| Customary business practice of banks concerning consecutive mortgage.pdf | 1 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| December 2022.pdf | 1 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| December 2025.pdf | 1 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| January 2025.pdf | 1 | 0.000 | 0.000 | 1.000 | 1.000 | 0.000 |
| July 2025.pdf | 1 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| June 2022.pdf | 1 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| Law on Funded Pensions.pdf | 1 | 0.000 | 0.000 | 0.000 | – | 1.000 |
| MARCH 2023.pdf | 2 | 0.000 | 0.000 | 0.500 | 0.000 | 0.500 |
| November 2022.pdf | 1 | 0.000 | 0.000 | 0.000 | – | 1.000 |
| November 2024.pdf | 1 | 0.000 | 0.000 | 0.000 | – | 1.000 |
| October 2023.pdf | 1 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| October 2025 (1).pdf | 1 | 0.000 | 0.000 | 0.000 | – | 0.000 |
| case study 10.pdf | 1 | 0.000 | 0.000 | 0.000 | – | 1.000 |
| 3-rd-qrt-2022.pdf | 2 | 0.500 | 0.500 | 1.000 | 1.000 | 0.500 |
| Case Study 2.pdf | 1 | 0.500 | 0.000 | 1.000 | 0.000 | 1.000 |
| Case study 8.pdf | 1 | 0.500 | 0.000 | 1.000 | 1.000 | 1.000 |
| Customary business practice regarding insurance companies setting a timeframe for clients to get documents required for insurance indemnification.pdf | 1 | 0.500 | 0.000 | 1.000 | 0.000 | 1.000 |
| Customary business practice regarding pawnshops notifying in writing the pledgor before sale of collateral.pdf | 1 | 0.500 | 0.000 | 1.000 | 1.000 | 1.000 |
| FSM Law_07.08.24_eng.pdf | 1 | 0.500 | 0.000 | 1.000 | 1.000 | 1.000 |

## Failed or partial items (33; first 40)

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
- Answer: 2022 թվականի հուլիս ամսին Ֆինանսական համակարգի միջնորդը հաճախորդներին ապահովել է 22,487,067 AMD փոխհատուցում։ 2022 թվականի սեպտեմբեր ամսին Ֆինանսական համակարգի միջնորդը հաճախորդներին ապահովել է 24,848,812 AMD փոխհատուցում։
- Judge: The system answered with partial monthly amounts rather than the quarterly total of 70,577,545 AMD stated in the passage; its cited figures are accurate for their months but do not answer the question. Missing/wrong: The question asks for the total compensation for July–September 2022, which is 70,577,545 AMD (from the Q3 2022 passage). The system instead gave only monthly figures for July (22,487,067) and September (24,848,812) and omitted August and the quarterly total.

### april-2021-d9b185-c1-hy — incorrect (generation)

- Document: April 2021.pdf; evidence rank (hybrid): 6; source document rank: 6
- Question: 2021 թվականի ապրիլին ապահովագրական ընկերությունների դեմ ներկայացված պահանջներից քանիսն էին վերաբերում ՄՏՊԼԻ ապահովագրությանը՝ ըստ Ֆինանսական համակարգի միջնորդի ամփոփագրի?
- Answer: 2021 թվականի ապրիլին Ֆինանսական համակարգի միջնորդի գրասենյակ ներկայացված պահանջներից՝ որոնք վերաբերում էին ապահովագրական ընկերություններին, 345-ը վերաբերում էին տարբեր տեսակի ապահովագրության, այդ թվում՝ ՄՏՊԼԻ (MTPLI) ապահովագրությանը։ Այդ թվում՝ 328 պահանջ էր վերաբերում ՄՏՊԼԻ (ներառյալ Բյուրոն) ապահովագրությանը։
- Judge: The system used the wrong month's report (May 2021), so its numbers 345 and 328 contradict the April 2021 passage stating MTPLI = 387; the cited excerpt does not support the answer to the April question. Missing/wrong: The answer cites May 2021 document (S2) figures (345 and 328) instead of the April 2021 document, where the correct figure for MTPLI claims against insurance companies is 387.

### april-2024-40d6b2-c3-hy — false_abstention (retrieval)

- Document: April 2024.pdf; evidence rank (hybrid): –; source document rank: 1
- Question: Ֆինանսական համակարգի միջնորդի գրասենյակը 2024 թվականի ապրիլին քանի հայտարարություն է քննարկել և կարգավորել, և ինչ գումար է հաճախորդներին փոխհատուցվել:
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### april-2026-83a953-c3-hy — incorrect (retrieval)

- Document: April 2026.pdf; evidence rank (hybrid): 15; source document rank: 2
- Question: Ապրիլ 2026-ի վիճակագրության համաձայն, Ֆինանսական համակարգի միջնորդի գրասենյակում քննված և կարգավորված պահանջների արդյունքում հաճախորդներին ընդամենը որքա՞ն գումար է փոխհատուցվել:
- Answer: Ապրիլ-հունիս 2026 թվականի ընթացքում Ֆինանսական համակարգի միջնորդը քննել և կարգավորել է 1,888 պահանջ, որի արդյունքում հաճախորդներին փոխհատուցվել է 139,403,521 դրամ։ Հուլիս-սեպտեմբեր 2026 թվականի տվյալների համաձայն՝ փոխհատուցված գումարը կազմել է 92,210,493 դրամ (1,691 պահանջ), իսկ հոկտեմբեր-դեկտեմբեր 2026 թվականին՝ 130,132,475 դրամ (1,727 պահանջ)։
- Judge: The question asks for the April 2026 compensation total, which the cited April 2026 passage states as 47,158,507 AMD over 702 claims. The system used other periods and sources, so its key figure is wrong and unsupported for the question asked, and it also used a currency term (դրամ) rather than AMD in a way that is acceptable but not the requested period. Missing/wrong: The system answered with April-June 2026 totals (1,888 claims, 139,403,521 AMD) from a different document, instead of the April 2026 figure of 702 claims and 47,158,507 AMD from the April 2026 passage. It also gave July-September and October-December figures that do not address the question.

### case-study-2-9df086-c4-hy — partially_correct (generation)

- Document: Case Study 2.pdf; evidence rank (hybrid): 1; source document rank: 1
- Question: Բանկը բողոքարկե՞լ է Միջնորդի որոշումը և ո՞ր փուլում է գործը այժմ:
- Answer: Միջնորդի որոշումը բողոքարկել են միայն որոշ դեպքերում, օրինակ՝ Case Study 2-ում, Case Study 15-ում, Case Study 9-ում և Annual Report 2022-ում նշված գործերում։ Case Study 7-ում և Case Study 8-ում նշված գործերով բանկը չի բողոքարկել Միջնորդի որոշումը։ Գործերի փուլը տարբեր է. Case Study 2-ում, Case Study 15-ում և Case Study 6-ում գործի քննությունը դեռ շարունակվում է (ongoing)։ Annual Report 2022-ում նշված գործով Երևանի առաջին ատյանի ընդհանուր իրավասության դատարանը մերժել է բանկի հայտը՝ չեղարկելու Միջնորդի որոշումը, սակայն բանկը վերաքննիչ բողոք է ներկայացրել, և դրա քննությունը նույնպես շարունակվում 
- Judge: The system does state the key fact that the Bank challenged the Mediator's decision and the examination is ongoing, but it muddles the answer with unrelated cases and misattributes Case Study 9 as challenged when the source says the Bank did not challenge it, plus mislabels some case numbers. Missing/wrong: The core answer (Bank challenged the decision; case examination is ongoing) is present in the system's point [3] for Case Study 2, but point [1] and [3] pad the answer with other cases (Case Study 15, 9, Annual Report 2022) and point [1] wrongly claims Case Study 9 involved a challenge, while S7 says the Bank did not challenge the decision in Case Study 9. Point [3] also cites Case Study 6 as ongoing, which is not in the cited excerpts (S6 is actually Case Study 2 content, so it is a mislabel). Case Study 6 and Case Study 7/8 labels are inconsistent with the sources (Case Study 8 is actually Case Study 11 in S8).

### case-study-7-d98140-c3-hy — partially_correct (generation)

- Document: Case study 7.pdf; evidence rank (hybrid): 5; source document rank: 3
- Question: Միջնորդը ո՞ր պայմանն է համարում էական՝ ընտանիքի անդամներին աֆիլացված անձ համարելու և նրանց մասին տեղեկատվությունը վարկառուի վարկային հաշվետվության մեջ ներառելու համար:
- Answer: Միջնորդը համարում է, որ ընտանիքի անդամներին աֆիլացված (կապված) անձ համարելու և նրանց մասին տեղեկատվությունը վարկային հաշվետվության մեջ ներառելու համար էական պայմանը կոյակցումն է և ընդհանուր տնտեսության կառավարումն է։ Ըստ Միջնորդի դիրքորոշման՝ ընտանիքի անդամների կապվածությունը հիմնված է ընդհանուր տնտեսություն վարելու փաստական և իրավական հնարավորության վրա, և այդ կարգավիճակը դադարում է, երբ այդ հնարավորությունը վերանում է (օրինակ՝ անդամի մահվան դեպքում)։
- Judge: The answer identifies the common household condition, which matches the reference, but muddies it with an extra cohabitation term and a typo, and cites S6 for content that mainly appears in S3. Support is present in the excerpts, so it is mostly faithful with some wording issues. Missing/wrong: The system's first sentence says the essential condition is 'կոյակցումն է և ընդհանուր տնտեսության կառավարումն է' (cohabitation and management of a common household), which is supported by S3; however the answer does not state clearly that the key condition is conducting a common household (համատեղ տնային տնտեսություն վարելը) as the Mediator's stated material condition, and it adds 'կոյակցումն' (a non-standard term, likely a typo for cohabitation) and the claim about 'փաստական և իրավական հնարավորություն' is from S3 rather than S6 as cited. The answer also mislabels the spouse exclusion and adds the death example which is extra but supported.

### case-study-8-8ee5f1-c1-hy — partially_correct (generation)

- Document: Case study 8.pdf; evidence rank (hybrid): 1; source document rank: 1
- Question: Ապահովագրության հաճախորդը ինչ գումարի վերադարձ է պահանջել ընկերությունից՝ BM դասի սխալ կիրառման պատճառով ավելցուկ ապահովագրավճարի համար;
- Answer: Ապահովագրության հաճախորդը պահանջել է վերադարձնել AMD 12,000 գումար՝ որպես սխալ կիրառված BM դասի պատճառով վճարված ավելցուկ ապահովագրավճար։ Ըստ մեդիատորի որոշման՝ ընկերությունը սխալմամբ կիրառել է BM 10-րդ դասը՝ փոխարենը BM 2-րդ դասի, ինչի հետևանքով հաշվարկվել է AMD 28,000 ապահովագրավճար, մինչդեռ ճիշտ հաշվարկը պետք է կազմեր AMD 18,200, և վերադարձի ենթակա գումարը կազմել է AMD 9,800։
- Judge: The primary answer of AMD 12,000 matches the passage and reference, but the added second paragraph introduces a different refund figure (AMD 9,800) from the mediator's decision, creating confusion about the amount requested, though the excerpt does support it.} Missing/wrong: The system correctly gives the requested refund amount of AMD 12,000 (from S1), but its additional mediator-decision claim that the refund due was AMD 9,800 is supported by S3 and conflicts with the claim figure; the answer presents both figures without clarifying which is the customer's request, which muddles the answer.

### charter-212eb2-c7-hy — false_abstention (retrieval)

- Document: Charter.pdf; evidence rank (hybrid): –; source document rank: –
- Question: Ինչ չափի տարեկան մանդատորային վճար է սահմանված ապահովագրական միջնորդների համար Հիմնադրամի կանոնադրության համաձայն։
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### customary-business-practice-of-banks-con-215dc8-c1-hy — false_abstention (retrieval)

- Document: Customary business practice of banks concerning consecutive mortgage.pdf; evidence rank (hybrid): 12; source document rank: 6
- Question: Բանկերի սովորութային գործելակերպի մասին փաստաթղթում, հաջորդական հիփոթեքի համաձայնություն տալու դիմաց բանկի վարչության սահմանած վճարի առավելագույն գումարը և տոկոսը որքա՞ն են:
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### customary-business-practice-regarding-in-a77ea4-c0-hy — partially_correct (generation)

- Document: Customary business practice regarding insurance companies setting a timeframe for clients to get documents required for insurance indemnification.pdf; evidence rank (hybrid): 1; source document rank: 1
- Question: Ֆինանսական համակարգի միջնորդի գրասենյակը ե՞րբ հարցում ուղարկեց Հայաստանում գործող բոլոր ապահովագրական ընկերություններին՝ ապահովագրական հատուցում վճարելու կամ չվճարելու որոշման ժամկետների մասին։
- Answer: Ֆինանսական համակարգի միջնորդի գրասենյակը հարցում է ուղարկել Հայաստանում գործող բոլոր ապահովագրական ընկերություններին 2024 թվականի մարտի 28-ին՝ պարզաբանելու, թե երբ են դրանք կայացնում որոշում՝ վճարել կամ չվճարել ապահովագրական հատուցում՝ ապահովագրական դեպքի մասին տեղեկացվելուց հետո։ Հարցման նպատակն էր պարզել, թե որոշակի ժամկետների շրջանակներում ինչպես են ապահովագրական ընկերությունները ստանում անհրաժեշտ փաստաթղթերը և կայացնում վերջնական որոշում՝ ապահովագրության պահանջատիրոջ իրավունքը նվազագույնի հասցնելու համար։
- Judge: The core date of March 28 matches the passage, but the system invents the year 2024, which the cited excerpts do not support. The Armenian is fluent. Missing/wrong: The answer adds the year 2024, which does not appear in the cited excerpts; the passage only says 'March 28th of this year'. The date itself (March 28) is correct.

### customary-business-practice-regarding-pa-d6ccdb-c1-hy — partially_correct (generation)

- Document: Customary business practice regarding pawnshops notifying in writing the pledgor before sale of collateral.pdf; evidence rank (hybrid): 3; source document rank: 3
- Question: Ինչ մեխանիզմ է նախատեսված գրավի առարկայի ուղղակի վաճառքի դեպքում, ըստ գրավատների դիրքորոշման՝ որը վերաբերում է Քաղաքացիական օրենսգրքի 249-րդ հոդվածի 2-րդ մասում նշված երկամսյա ժամկետին;
- Answer: Ըստ գրավատների դիրքորոշման՝ որոշ գրավատներ կարծում են, որ Քաղաքացիական օրենսգրքի 249-րդ հոդվածի 2-րդ մասով նախատեսված երկամսյա ժամկետը չի վերաբերում գրավատների գրավի առարկային, և գրավատները պետք է իրացնեն գույքը՝ չհետևելով այդ կանոնին։ Գրավատները հիմնավորում են իրենց դիրքորոշումը՝ հղում անելով Քաղաքացիական օրենսգրքի 255-րդ հոդվածի 7-րդ մասին, որը, ըստ նրանց, կարգավորում է գրավատների կողմից գրավի առարկայի իրացման կարգը։
- Judge: The answer correctly reports that some pawnshops consider the two-month period of Article 249(2) inapplicable and rely on Article 255(7), but it leaves out the customary business practice basis, which is the key link in the reference answer. The rest is supported by the cited excerpt and the Armenian is fluent. Missing/wrong: The answer omits that pawnshops ground their practice in customary business practice (սովորութային գործարար պրակտիկա), which the reference and passage identify as the basis for relying on Article 255(7). It also adds a slight gloss that Article 255(7) 'regulates the sale procedure', which the passage does not state.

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
- Answer: Եթե հայցը ներկայացնում է հաճախորդի ներկայացուցիչը, ապա հայցին պետք է կցվի ներկայացուցչի լիազորությունները հաստատող ճիշտ կազմված վստահագրության (procuration) պատճենը։ Նորացված տարբերակով (07.08.24), բացի վստահագրության պատճենից, պահանջվում է նաև կցել հաճախորդի ներկայացուցչի ինքնությունը հաստատող փաստաթղթի պատճենը։
- Judge: The answer names both required documents, but it presents the procuration-only rule as the primary requirement and treats the identity copy as an extra update, which muddles the current requirement. Its claims are supported by the cited excerpts, and the Armenian is fluent. Missing/wrong: The answer's first point says only a procuration copy is required, which is the older wording. The current version (S3) requires a duly issued procuration and a copy of the representative's identity document together. The answer also describes the procuration as a copy, while S3 says 'duly issued procuration'.

### january-2025-b19c73-c2-hy — incorrect (retrieval)

- Document: January 2025.pdf; evidence rank (hybrid): –; source document rank: –
- Question: 2025 թվականի հունվարին Ֆինանսական համակարգի միջնորդի կողմից կարգավորված պահանջագրերի արդյունքում հաճախորդներին ընդամենը որքան գումար է փոխհատուցվել?
- Answer: 2025 թվականի հունվար-մարտ ամիսներին (1-ին եռամսյակ) Ֆինանսական համակարգի միջնորդը դիտարկել և կարգավորել է 1,706 պահանջագիր, որի արդյունքում հաճախորդներին փոխհատուցվել է 102,461,170 ՀՀ դրամ։
- Judge: The system cited the 1st quarter 2025 document and gave the cumulative quarterly total instead of the January-only figure, so it answers a different question; its claim is supported by its excerpt but is not the requested value. Missing/wrong: The system answered with the Q1 (January-March) figures of 1,706 claims and 102,461,170 AMD from a different document, while the question asks about January 2025 only: the correct answer is 25,155,756 AMD from 487 claim statements, found in the January 2025 document.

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

### law-on-payment-and-settlement-systems-5ff760-c13-hy — partially_correct (generation)

- Document: Law on Payment and Settlement Systems.pdf; evidence rank (hybrid): 5; source document rank: 1
- Question: Վճարային և հաշվարկային համակարգի ստեղծման թույլտվության դեպքում, քանի օր անց է թույլտվությունը համարվում տրված, եթե ԿԲ-ն փաստաթղթերը ստանալուց հետո չի ծանուցել անհամապատասխանության մասին:
- Answer: Եթե Կենտրոնական բանկը (ԿԲ) չի ծանուցում փաստաթղթերի անհամապատասխանության կամ անավարտ տեղեկատվության մասին, թույլտվությունը համարվում է տրված 5 աշխատանքային օրվա ընթացքում՝ փաստաթղթերը ստանալու պահից։
- Judge: The core number of five days and the deemed-granted rule are correct, but the answer adds 'working days' which is not in the passage, and cites the wrong article excerpt for creation permission. Missing/wrong: The system says 5 working days (աշխատանքային օրվա), while the passage says five days (without specifying working days). The cited excerpt S5 is about overseas PSS participation, not the creation permission under Article 5(3) in paragraph 4 of the source; the correct period of five days upon receipt of documents is present but the 'working' qualifier is unsupported.

### march-2023-cd8719-c2-hy — false_abstention (generation)

- Document: MARCH 2023.pdf; evidence rank (hybrid): 1; source document rank: 1
- Question: 2023 թվականի մարտին Ֆինանսական համակարգի միջնորդի գրասենյակ քանի՞ բնական անձանց դիմում է ստացել CMTPLI (ներառյալ Բյուրոն) ապահովագրական կազմակերպությունների դեմ ապահովագրության տեսակով։
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### march-2023-cd8719-c3-hy — incorrect (retrieval)

- Document: MARCH 2023.pdf; evidence rank (hybrid): 12; source document rank: 11
- Question: 2023 թվականի մարտին Ֆինանսական համակարգի միջնորդը հաճախորդներին ընդամենը որքա՞ն փոխհատուցում է վճարել:
- Answer: 2023 թվականի մարտին Ֆինանսական համակարգի միջնորդը հաճախորդներին վճարել է 85,281,849 AMD փոխհատուցում։
- Judge: The question asks for March 2023 alone, and the passage states 36,008,970 AMD for March; the system instead cited the Q1 cumulative figure from a different document, which does not answer the question. Missing/wrong: The system gave 85,281,849 AMD, which is the January–March cumulative figure, instead of the March-only compensation of 36,008,970 AMD stated in the source passage.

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
- Answer: Ֆինանսական միջնորդի որոշմամբ՝ ընկերությանը պատահարի մասին ծանուցումը պետք է կատարվեր 40 րոպեվա ժամկետում, որը սկսում է հաշվել այն պահից, երբ ապահովագրված կամ մեքենայի օրինական տիրապետողը գիտակցում է ապահովագրական դեպքի մասին։ Ըստ S2 աղբյուրի՝ 25.03.2022-ին, ժամը 17:15-ին, երբ հաճախորդը գտնվում էր ոստիկանությունում և ստորագրում էր արձանագրությունը, նա իմացավ պատահարի մասին, և 40 րոպեանոց ժամկետը սկսեց հաշվել այդ պահից, որի ընթացքում հաճախորդը կատարեց ծանուցման պարտավորությունը։ Սակայն S3 աղբյուրի համաձայն՝ մեկ այլ դեպքում (2024 թ. հոկտեմբերի 11) պատահարը տեղի է ունեցել ժամը 10:40-ին, իսկ ընկերո
- Judge: The 40-minute deadline is correct, but the system mixes in an unrelated case where notification was timely and frames the late notification as an "another case" example rather than the Mediator's conclusion in this decision. The cited S2 excerpt is not the document in question, so the answer is only partly faithful to the relevant passage. Missing/wrong: The answer never states plainly that, in the Regression.pdf case, the Company was notified after the 40-minute deadline and the Customer failed to prove an exception. It instead presents a different 2022 case (Annual Report, S2) where the client complied, and it attributes the late-notification claim to a different 2024 incident taken from the Company's objection rather than the Mediator's finding.

### case-study-10-f055a4-c4-hy — false_abstention (generation)

- Document: case study 10.pdf; evidence rank (hybrid): 1; source document rank: 1
- Question: Միջնորդի որոշման համաձայն, ո՞ր ամսաթվին Հաճախորդն իմացել է ավտոմեքենայի վթարի մասին և ի՞նչ գումար է ենթակա վճարման իր պահանջով։
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### claim-lodged-against-a-bank-in-connectio-90623d-c2-hy — partially_correct (generation)

- Document: claim lodged against a bank in connection with annulment of a payment order.pdf; evidence rank (hybrid): 2; source document rank: 1
- Question: Ինչ պատասխան ստացավ բանկը սպառողի հանձնարարագրի հիմամբ փոխանցումը չեղարկելու խնդրանքի վերաբերյալ 2010 թվականի սեպտեմբերի 9-ին Նյու Յորքի թղթակցող բանկից։
- Answer: 2010 թվականի սեպտեմբերի 9-ին բանկը ստացավ պատասխան Standard Chartered Bank of New York թղթակցող բանկից, որում նշված էր, որ օգտվողի բանկը 2010 թվականի սեպտեմբերի 1-ին կատարել է վճարումը։ Պատասխանում նաև նշվում էր, որ օգտվողը հրաժարվել է վերադարձնել գումարը, և բանկին խորհուրդ էր տրվում դիմել օգտվողին անձամբ։
- Judge: The system correctly captures the refusal to return money and advice to contact the beneficiary, but misstates the paying bank as the user's bank rather than the beneficiary's bank, and its date interpretation is an unflagged assumption. The cited excerpt supports the claims apart from that bank identity mismatch. Missing/wrong: The system says the beneficiary's bank made the payment on 2010 September 1, but the passage says 01/09/2010, which is ambiguous; the reference reads it as 1 September 2010 (DD/MM), so this is acceptable. The main issue is the answer names the reply as from the correspondent bank as the source of the statement that the 'user's bank' made the payment, and it says 'օգտվողի բանկը' (user's bank) instead of the beneficiary's bank (շահառուի բանկ), which misidentifies the paying bank. The answer also omits that the sender was advised to contact the beneficiary, which it does include, so the main error is the wrong bank identity.

### claim-lodged-against-a-bank-in-connectio-b323b2-c1-hy — false_abstention (generation)

- Document: claim lodged against a bank in connection with sale of collateral.pdf; evidence rank (hybrid): 1; source document rank: 1
- Question: Ո՞ր գումարն է հաճախորդը պահանջել բանկից որպես փոխհատուցում՝ իր տան աճուրդից հանելու համար վճարված ծախսերի դիմաց, ըստ միջնորդի գրասենյակում ներկայացված դիմումի:
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### claim-lodged-against-an-insurance-compan-37c5ae-c1-hy — false_abstention (retrieval)

- Document: claim lodged against an insurance company in connection with insurance indemnification.pdf; evidence rank (hybrid): 13; source document rank: 3
- Question: Ո՞ր կառավարության որոշմամբ է սահմանված ուղևորափոխադրումներ տաքսիով կազմակերպելու լիցենզավորման կարգը, որը ապահովագրական ընկերությունը նշել է իր մերժման հիմնավորման մեջ:
- Answer: Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։

### claim-lodged-against-an-insurance-compan-565400-c2-hy — partially_correct (generation)

- Document: claim lodged against an insurance company in connection with motor vehicle insurance.pdf; evidence rank (hybrid): 1; source document rank: 1
- Question: Ապահովագրական ընկերությունը պայմանագիր կնքելուց առաջ ի՞նչ ստուգումներ է կատարում հաճախորդի նկատմամբ, համաձայն Միջնորդի գրասենյակի հետ գրագրության մեկ գործի։
- Answer: Համաձայն Միջնորդի գրասենյակի հետ գրագրության, ապահովագրական ընկերությունը պայմանագիր կնքելուց առաջ ստուգում է հաճախորդի ինքնությունը, օրինականությունը և իրավունքները (կարողությունը), ինչպես նաև նրա հատկացված լինելը պայմանագիր կնքելու համար։ Նշված ստուգումները պարտադիր են ըստ ընկերության ներքին կանոնների, կարգերի և քաղաքականությունների, որոնք կարգավորում են ապահովագրական պայմանագրերի կնքումը։
- Judge: The answer identifies authenticity, legitimacy and capacity correctly but garbles the 'competence to enter into contract' element with an incorrect Armenian phrase, making that essential fact wrong. The additional claim about mandatory status is supported by the cited excerpt but the Armenian wording is somewhat awkward and partly imprecise. Missing/wrong: The answer renders 'competence to enter into contract' as 'հատկացված լինելը' (being allocated/assigned), which is a mistranslation; it also mislabels 'capacity' as 'իրավունքները' (rights) with '(կարողությունը)' in parentheses, muddling the terms. The core three checks (authenticity, legitimacy, capacity) are present, but the competence element is garbled. The second point about mandatory nature per internal rules is supported by S4 but S4 is a decision excerpt, not the Company's own statement that checks are obligatory in a general sense.

