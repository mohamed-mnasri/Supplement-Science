# Data Readiness Report

Phase 1 report, 2026-12-07. Status: **approved by Mohamed 2026-12-07** (PR #1).

**Overall: Ready with limitations.** Real records show the data is better than Phase 0 assumed. DSLD labels hold genuine marketing claims (not only short FDA statements), and NIH links labels of the same product, so historical tracking is feasible. Open-access research covers all eight shortlisted ingredients, including null and contradicting trials. The main limits are messy units and serving sizes, a DSLD snapshot that is about 14 months old, an open-access coverage gap of roughly 60 to 75% of trials, and two sources whose reuse terms still need confirming.

Method: small samples pulled in Claude's cloud workspace (ADR-008): 252 DSLD labels plus 118 related labels, PubMed/PMC counts for 8 ingredients, and 40 PMC Cloud metadata files. Scripts and raw outputs are kept in the project files, not in this repository. All numbers below come from those samples; heuristic figures are marked as such.

## Source status

| Source | Access verified | Licence | Status |
| --- | --- | --- | --- |
| DSLD API v9 | Yes: v9.6.0, no key, about 500 requests at 0.3 s spacing with 0 failures | CC0 1.0 (API docs) | Ready with limitations |
| PubMed / PMC E-utilities (discovery) | Yes: counts and searches, no key | NCBI usage policy; metadata only | Ready |
| PMC Cloud Service on AWS (full text) | Yes: per-article JSON, XML, text; no account | Per article; 40/40 sampled CC BY articles carried `license_code: CC BY` | Ready |
| ODS fact sheets | Partly: scripted access blocked by Cloudflare (HTTP 403); read through a web fetch | Not stated on the page; US federal work is usually public domain | Requires additional investigation |
| Crossref retractions (incl. Retraction Watch) | Yes: API reachable, 82,438 retraction records, no key | Dataset licence not confirmed | Requires additional investigation |

## DSLD findings

Sample: 252 labels from 9 searches (28 top hits each). The index snapshot is dated 2025-09-25, so new products from the last ~14 months are missing. Creatine alone matches 3,957 labels (1.84% of the index), which implies about 215,000 labels in total.

| Field | Finding |
| --- | --- |
| Identifiers | DSLD `id`, UPC on 222/252, `productVersionCode` non-empty on 252/252 |
| Status | 114/252 off market; events give "Date entered into DSLD" and "Off Market" only |
| Ingredients | 1,694 rows; 99 (6%) without a quantity; forms recorded (creatine monohydrate, HCl, anhydrous, branded forms such as Con-Cret and MagnaPower) |
| Units | Inconsistent spellings: `mg`, `Gram(s)`, `g`, `grams`, `Calorie(s)`, `{Calories}`, `NP`; 20 quantities use `<` |
| Serving units | 18 spellings for 6 concepts (e.g. Capsule, Veg Capsule, Veggie Capsule, Vegetarian Capsule) |
| Proprietary blends | 142 blend rows on 89/252 labels (35%); 20 blend rows have no quantity |
| Label statements | 2,307 candidate marketing statements after removing storage, allergy, FDA and trademark text |
| Contacts | Company names and phone numbers (business data); will be excluded |

### Claim quality (Feature 1)

Keyword heuristic, not human-labelled, so precision is unknown:

| Measure | Value |
| --- | --- |
| Statements naming an outcome (strength, endurance, recovery...) | 18.0% |
| Outcome plus comparison language (increase, faster, than...) | 7.7% |
| Outcome plus comparison plus a number | 3.6% |
| Labels with at least one outcome-and-comparison statement | 108/252 (43%) |
| Statements with a duration / population / dose | 2.4% / 8.6% / 10.0% |

Rich examples exist, for instance: "Eight weeks of supplementation ... in male collegiate athletes ... produced significant increases in several performance variables compared to those athletes taking 34g carbohydrate formula alone", and "189% Superior Absorption vs. Ordinary Creatine ... with 1/4 the Dose". ADR-001's mixed claim sources remain right, but DSLD supplies more real, assessable claims than expected.

### Lineage (Feature 9)

`labelRelationships` appear on 192/252 labels (76%). Types seen: "Image difference, same product" (371), "Package size difference, same product" (331), "Flavor difference" (292), "Bundle set" (9). Version codes form visible chains, for example one beta-alanine product runs "CODE 2007 V2" to "CODE 2007N V12" across labels entered 2011 to 2024.

Of 118 "Image difference, same product" pairs compared after unit normalisation:

| Outcome | Pairs |
| --- | --- |
| Identical formulation | 50 |
| Same ingredients, different amounts or serving | 31 |
| Different ingredient set | 37 |

Limits: NIH asserts "same product", but not the order of versions. Order must be inferred from entry dates and version codes, and entry dates are capture dates, not reformulation dates. Some of the 31 are still naming artefacts (serving unit spellings), so every detected change needs normalisation and a manual check before it counts as confirmed.

## Scientific evidence findings

Counts per ingredient, 2026-12-07. Context filter: exercise, athletes, resistance training, performance or muscle. PubMed and PMC searches work differently, so the gap column is approximate.

| Ingredient | PubMed RCTs | PubMed reviews/meta-analyses | PMC CC BY | PMC CC BY trial-like | PMC CC BY reviews | CC BY trials vs PubMed RCTs |
| --- | --- | --- | --- | --- | --- | --- |
| Creatine | 1,417 | 365 | 3,329 | 367 | 158 | ~26% |
| Caffeine | 1,066 | 225 | 1,342 | 334 | 109 | ~31% |
| Whey protein | 419 | 59 | 516 | 132 | 33 | ~32% |
| BCAAs | 240 | 47 | 656 | 61 | 17 | ~25% |
| EAAs | 209 | 35 | 760 | 48 | 12 | ~23% |
| Beta-alanine | 117 | 39 | 274 | 45 | 23 | ~38% |
| Citrulline | 116 | 22 | 272 | 59 | 15 | ~51% |
| Plant protein | 115 | 20 | 516 | 36 | 15 | ~31% |

- CC0 is negligible (at most 11 articles per ingredient), so the corpus is effectively CC BY.
- Relevance: in the top 40 CC BY results, about half of titles are supplementation studies (creatine 20-23, caffeine 10-14, citrulline 19-21). Noise comes from creatine kinase as a biomarker, animal studies and coffee studies, so a screening step is required.
- Contradicting evidence is present, e.g. "Creatine fails to augment the benefits from resistance training..." and "Creatine Loading Does Not Preserve Muscle Mass or Strength During Leg Immobilization...".
- PMC Cloud metadata carries `license_code`, `is_retracted`, PMID and DOI per article, so licence filtering (ADR-003) and retraction flags are cheap.
- ODS "Exercise and Athletic Performance" fact sheet (last modified 2026-10-25, about 150 references) covers all shortlisted ingredients with short evidence summaries: useful as a sanity check for verdicts, not as a corpus.

## Feature readiness

| Feature | Status | Main limitation |
| --- | --- | --- |
| 1 Claim Compiler | Ready with limitations | Assessable claims are a minority of statements; heuristic not yet validated |
| 2 Ingredient vs Evidence Gap | Ready with limitations | Unit and serving normalisation; 20 blends without amounts in the sample |
| 3 Evidence Review | Ready with limitations | Open-access gap; relevance screening needed |
| 4 Supplement Comparison | Ready with limitations | Prices are user-entered by design |
| 5 Multilingual RAG | Ready with limitations | Depends on evaluation set (ADR-009); no data blocker |
| 6 Research Quality Assessment | Ready with limitations | Funding and conflicts structured in most, not all, articles; sample size needs extraction from methods text |
| 7 Evidence levels | Ready with limitations | Exact-product evidence will be rare (manufacturer-funded studies only) |
| 8 Explainable verdicts | Ready with limitations | Depends on 2, 3, 6 and 7 |
| 9 Historical tracking | Ready with limitations | Same-product links confirmed by NIH; version order and dates inferred |

## Recommended initial dataset

| Item | Recommendation | Reason |
| --- | --- | --- |
| Labels | 1,500-3,000 across the shortlist | API is quick (about 0.5 s per label); enough for normalisation and comparison |
| Papers | Screen about 3,000 CC BY candidates to 800-1,500 relevant; about 300 for the creatine slice | Matches open-access supply and laptop-scale embedding |
| Evaluation claims | 150-250, human-labelled | 43% of sampled labels have at least one candidate claim |
| Historical pairs | 30-50 confirmed changes | 68 of 118 sampled pairs showed some difference before manual checks |

## Remaining items

1. DSLD bulk download and rate limits: still not documented (the API guide page has no content); ingestion throttles and backs off.
2. ODS reuse terms: confirm (page footer not readable from here).
3. Retraction Watch dataset licence through Crossref: confirm.
4. Funding and conflict-of-interest fields: checked 2026-12-07 on 20 CC BY trials. All 20 have funding and conflict text; 17 have a structured `funding-group` and 16 a structured conflict statement; 19 mention limitations. Feature 6 moves to Ready with limitations.
5. Claim heuristic precision: measure when the evaluation set is labelled.
6. Feature 9 scope: settled by ADR-010 (approved 2026-12-07), back in core scope.
