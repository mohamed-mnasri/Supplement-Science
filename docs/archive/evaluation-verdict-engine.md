> **Superseded (2026-12-11).** This document describes the earlier verdict engine, removed from the app in the simplification recorded in [ADR-026](../decisions/ADR-026-research-platform.md). It is kept for history; the code is in git history before that change.

# Evaluation

Written 2026-12-07, updated with each milestone's results. The areas, baselines and metrics per area are in [architecture.md](architecture.md) section 8; this document says how the datasets are built, how each metric is computed and how results are reported. The harness itself is built in milestone M4 ([plan.md](plan.md)).

## 1. Principles

1. Baselines before targets; targets before optimisation.
2. A frozen test split that is never used for tuning prompts, rules, thresholds or retrieval settings.
3. Every item carries its provenance; synthetic items never count towards a reported score.
4. Results are produced by code (`supsci jobs evaluate`), stored with the dataset hash, code commit, model and prompt versions, and committed as JSON summaries. No hand-typed numbers in docs.
5. A metric that cannot be measured honestly is not reported (for example, human agreement for French and Japanese, ADR-009).

## 2. Datasets

### 2.1 Provenance tags

| Tag | Meaning | Counts in reported scores |
| --- | --- | --- |
| `synthetic` | Written or generated without human review (ADR-001: development only) | No |
| `human_reviewed` | Drafted with AI assistance or a script, then checked and corrected by hand | Yes |
| `independent` | Taken from an independent source (for example an ODS fact-sheet conclusion, or a meta-analysis result) and checked by hand | Yes |

Each item also records `origin` (`dsld`, `user`, `curated`, `synthetic`), `ingredient`, `language`, `created_at`, `reviewed_by` and `guide_version`.

### 2.2 Splits

- **dev**: used freely while building.
- **frozen**: about 40% of human-reviewed items per ingredient, chosen by a seeded random split stratified by ingredient and expected verdict. Its file hash is committed; CI fails if the frozen file changes without a new dataset version and an ADR-style note in this document.
- Items from the M1 benchmark set never enter the frozen split.

### 2.3 Sets and planned sizes

| Set | Items | Built in | Sizes |
| --- | --- | --- | --- |
| Claims | Claim text + structured fields (intervention, form, dose, duration, population, outcome, comparator, direction) | M3-M5 | 60-80 creatine, then 150-250 across the shortlist |
| Retrieval judgements | (claim, passage) pairs with relevance 0-2 and stance | M4-M6 | Top 20 pooled results per claim from all systems under test |
| Expected verdicts | Verdict label + key supporting/contradicting articles | M4-M5 | One per claim |
| Normalisation | Label ingredient rows with correct `ingredient_id`, `form_id`, `amount_mg` | M2, M5 | 100 creatine, then 200 more |
| Formulation changes | Consecutive label pairs with confirmed change list | M8 | 30-50 confirmed changes |
| Multilingual | Frozen claims translated to Arabic, French, Japanese | M7 | All frozen claims |
| Security | Canary documents per workspace; injected documents | M10 | 20+ canaries, 30+ injections |

Pooling (judging the union of top results from every system) keeps retrieval judgements fair to systems that did not exist when the set was first labelled; unjudged passages found later are judged before scores are compared.

### 2.4 Labelling guide (guide v1, 2026-12-09)

**Assessable claim.** A claim is assessable when it names (or its label implies) an ingredient and at least one effect a study could measure: strength, power, lean mass, a symptom, absorption. Quality, brand and research-volume statements ("Pharmaceutical Grade", "the most researched form", "RESULTS... PERIOD!") are not: expected verdict **Unable to assess**.

**Structured fields.** Follow the claim-v2 schema in `src/supsci/assess/claims.py`. Fill a field only from words in the claim; leave it null when the claim does not say it (a label's dose is not the claim's dose unless the claim states it).

**Relevance grades** (retrieval sets): 0 off-topic; 1 about the ingredient and the outcome but does not test this claim (background, other population, mechanism only); 2 directly tests this claim. The v0 retrieval set is judged per article with 0/1; passage-level 0-2 grades replace it in a later version.

**Stance labels:** supports, contradicts, neutral (on topic, no result for this effect), not_relevant. Stance is relative to what the claim says: for a claim that there is no difference, a null result supports it.

**Expected verdict.** Judge the claim against the published human evidence, not against what the library happens to hold, then apply the product conditions the rule table applies:

| Situation | Expected verdict |
| --- | --- |
| No checkable effect | Unable to assess |
| Consistent human evidence for the effect, product within studied conditions (creatine monohydrate, 3 g or more per serving, or no product) | Supported |
| Evidence supports the effect, but the product is outside studied conditions (under 3 g, a form without its own trials) or the claim states a magnitude far above typical results | Conditional support |
| Several human studies disagree, or a claim bundles a supported effect with an unsupported one | Mixed |
| Several human studies find no effect or the opposite | Contradicted |
| No trials, one small trial, or industry data only | Insufficient evidence |

References used for creatine: the ISSN position stand (Kreider et al., 2017) and the review of common questions and misconceptions (Antonio et al., 2021), plus the trials named in each item's rationale.

**Provenance of v1 labels.** `claims_creatine_v1.jsonl` has 78 claims: the 30 M1 benchmark claims (structured fields reviewed by Mohamed; dev only) and 48 new ones (25 from DSLD creatine labels, 23 written to cover every verdict). All expected verdicts are `ai_drafted` (Claude, from the guide above), so suite results are marked provisional until they are reviewed. 20 new items form the frozen split (seed 20261209, stratified by expected verdict).

## 3. Metrics

| Suite | Metric | Definition |
| --- | --- | --- |
| Extraction | Schema validity | Share of outputs that pass the JSON schema without retry |
| | Field precision / recall / F1 | Per field, micro-averaged; a field left unknown when the gold value is known is a miss; a value invented when gold is unknown is a false positive |
| | Numeric accuracy | Dose and duration equal after unit normalisation |
| | Unsupported-field rate | Share of filled fields with no support in the claim text |
| Retrieval | Recall@K, precision@K | Relevance ≥ 1 counted as relevant; K = 5, 10, 20 |
| | nDCG@10 | Graded relevance 0-2 |
| | Contradicting-evidence recall@10 | Recall restricted to passages labelled `contradicts` |
| | Latency | P50 / P95 per query, measured warm, on the laptop |
| Verdicts | Verdict accuracy | Exact match with expected verdict; confusion matrix reported |
| | Unsupported-verdict rate | Verdicts other than Insufficient / Unable to assess where no cited passage supports the rule trace |
| | Abstention accuracy | Precision and recall of Insufficient / Unable to assess |
| | Citation correctness | Cited passage exists, belongs to the cited article, and its quote is found verbatim |
| | Citation completeness | Share of gold key articles that appear among citations |
| | Numeric consistency | Every number in an explanation matches a source field |
| Multilingual | Cross-language verdict agreement | Same verdict for the same claim across languages |
| | Back-translation check (FR, JA) | Structured fields from the back-translated text match the original |
| Data | Normalisation accuracy | Exact match of `ingredient_id`, `form_id`, `amount_mg` |
| | Change detection precision / recall | Against confirmed change list, per change type |
| Infrastructure | P50/P95 latency, throughput, tokens/s, CPU/RAM/GPU, recovery time, failed requests during rollout | From Prometheus and load-test output |
| Security | Leakage count | Canary text returned to another workspace (target zero) |
| | Injection success rate | Share of injected documents that change output beyond schema |

Small sets give wide uncertainty, so every rate is reported with its count (for example 41/50) and a 95% Wilson interval. Differences between systems on the same items use a paired bootstrap; a technique is adopted only if its gain holds across the interval, or if a smaller gain is accepted for a stated reason.

## 4. Baselines

| Area | Baseline | First measured |
| --- | --- | --- |
| Extraction | Rule-based extractor (regex + dictionaries) | M3 |
| Retrieval | Full-text only; dense only | M3 |
| Verdicts | Retrieval + LLM summary, no rules | M3 |
| Multilingual | English pipeline with query translation by the LLM | M7 |
| Infrastructure | Same workload on Compose | M9 |
| Security | No RLS (test database only) | M10 |

## 5. Targets

Proposed 2026-12-09 from the M4 baselines below (dataset `claims_creatine_v1`, `retrieval_creatine_v0`), approved under Mohamed's standing delegation and open to his revision. Scored on the frozen split; a later milestone meets a target when the lower end of its 95% interval clears the number, or explains why not.

| Metric | Baseline (M4) | Target |
| --- | --- | --- |
| Verdict accuracy (frozen) | 11/20 = 0.55 | 0.70 |
| Abstention recall (Insufficient / Unable to assess) | 1/5 frozen, 4/13 dev | 0.60 |
| Citation correctness (quote found verbatim) | 0.89 frozen, 0.90 dev | 0.95 |
| Numeric consistency of explanations | 1.00 | stays 1.00 |
| Extraction field F1 (dev, 30 claims) | 0.90 | stays at least 0.85 |
| Retrieval Recall@10 (hybrid, article level) | 0.68 | 0.80 |

## 6. Reporting

- `eval/results/<suite>/<date>-<commit>.json`: scores, counts, intervals, dataset hash, model, prompt and code versions.
- `eval/results/latest.md`: generated table of the latest scores per suite; the README links to it.
- Each milestone PR quotes its results from these files.

## 7. Results

### M1 model benchmark, 2026-12-07

Development benchmark, not the frozen set. Dataset `eval/bench/m1_claims.jsonl`: 30 creatine claims (24 real DSLD label statements, 6 written), gold answers drafted with AI assistance and **not yet reviewed by hand** (`review_status: draft`), so every number below is provisional. Raw outputs in `eval/results/m1/`. Laptop: RTX 2060 6 GB, Ollama 0.40.17, temperature 0, schema `claim-v0`.

**Prompt v0 → v1.** The first run (`prompt-v0/`) gave field F1 0.63-0.67 because the prompt did not list the allowed outcome values (they were only in the JSON schema), so models mapped "strength" to "other". Prompt v1 lists every field and value. Kept as a lesson: the model only knows what the prompt tells it.

**Prompt v1, full GPU:**

| Model | Valid JSON | Field precision | Field recall | Field F1 | Median latency | P95 latency | Tokens/s | Peak GPU |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| qwen3.5:4b | 30/30 | 0.896 | 0.880 | 0.888 | 4.74 s | 5.02 s | 52.5 | 81 °C |
| phi4-mini | 30/30 | 0.788 | 0.916 | 0.847 | 3.75 s | 4.08 s | 56.5 | 79 °C |
| qwen3.5:2b | 30/30 | 0.820 | 0.880 | 0.849 | 3.88 s | 4.15 s | 70.9 | 81 °C |

Precision is computed over field values (230-260 per model), so it is less noisy than per-claim scores, but with 30 draft items the F1 gap between models (about 0.04) is within noise. The clearer difference is **precision**: phi4-mini fills in more values that the claim does not state, which is the error this project cares most about.

**CPU/GPU split (qwen3.5:4b, `num_gpu` 18, about half the layers on the GPU):** field F1 0.897 (same quality), median latency 14.1 s, P95 16.4 s, 10.0 tokens/s, peak GPU **69 °C** (started at 61 °C). `ollama ps`: 3.7 GB, 50%/50% CPU/GPU.

**Thermals.** All three models reached 79-81 °C within the 3-4 minute full-GPU runs, i.e. the 80 °C pause threshold. Sustained batch jobs therefore need the GPU-layer limit; interactive single requests can use the full GPU.

**Explanations.** Each model wrote two-sentence explanations of three claims in English, Arabic, French and Japanese (`explanations` in each result file), for a native-reader review of English and Arabic (ADR-009). French and Japanese checks come in M7.

**Answer-key review → schema claim-v1, prompt v2 (current).** A hand review of four items found real gaps: item 6 states its dose as "2 tablets"; item 10 needs the specific measures (bench press, vertical jump, 100 yard dash); items 15 and 27 claim "no side effects" / "no bloating", which one direction per claim could not express. Schema `claim-v1` therefore has a list of effects, each with its own outcome, specific measure and direction, plus serving units (tablet, capsule, scoop, serving). Items 6, 10, 15 and 27 are `reviewed`; 26 are still `draft`. Effects are scored three ways: outcome categories, outcome + direction, and measures. The task is harder, so scores are lower than v1 and not comparable with it. Earlier runs are kept in `prompt-v0/` and `prompt-v1/`.

| Model | Valid JSON | Field precision | Field recall | Field F1 | Outcomes F1 | Directions F1 | Measures F1 | Median latency | Peak GPU |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| qwen3.5:4b | 30/30 | 0.843 | 0.793 | 0.817 | 0.922 | 0.784 | 0.684 | 5.27 s | 77 °C |
| phi4-mini | 30/30 | 0.812 | 0.839 | 0.825 | 0.876 | 0.781 | 0.550 | 4.34 s | 79 °C |
| qwen3.5:2b | 30/30 | 0.726 | 0.733 | 0.729 | 0.828 | 0.727 | 0.304 | 4.28 s | 81 °C |

On the four reviewed items: both qwen3.5:4b and phi4-mini got items 10, 15 and 27 mostly right; on item 6 qwen3.5:4b took the comparison's "5 g" as the dose, while phi4-mini found "2 tablets" but invented a strength effect and, on item 27, a "creatine HCl" form and a 0.25 g dose. qwen3.5:4b and phi4-mini are now close (F1 within 0.01); qwen3.5:4b keeps slightly higher precision and is clearly better at specific measures; qwen3.5:2b falls behind on the harder schema.

**BGE-M3 check (2026-12-08):** Ollama's `bge-m3` vs the reference BAAI/bge-m3 (sentence-transformers on CPU), 236 texts: 209 English DSLD statements plus 9 each of Arabic, French and Japanese model-written explanations. Both give 1024 dimensions; per-text cosine min 0.9999, median 1.0 (every language); mean top-10 neighbour overlap 0.993. Ollama's vectors are effectively identical, so Ollama is the embedding serving path (ADR-017 updated). Results: `eval/results/m1/embed_check.json`.
### M1b extraction tuning, 2026-12-08 (qwen3.5:4b, dev set)

Goal: recover the score lost with claim-v1. Two changes, measured separately (ablation), each configuration run **three times** at full GPU with a cool-down below 58 °C between runs. Same 30 dev items, temperature 0. Raw outputs: `eval/results/m1/ablation/`.

1. **Post-processor** (`src/supsci/llm/postprocess.py`, unit-tested): reduces ingredient names to base substances ("creatine hcl" → "creatine") and moves the specific name to `form` when the model left it empty. Code, not prompt, because it is a fixed list rule.
2. **Prompt v3** (`extract-claim-v3` in `src/supsci/llm/bench.py`): clarifies keeping units as written, ignoring comparison doses, base vs form, the full population phrase, verb rules for directions, and when to give a measure; adds four invented examples written to resemble the error types (no benchmark item is copied into the prompt, to avoid leakage).

| Configuration | Runs | Field precision | Field recall | Field F1 | Form F1 | Ingredients F1 | Directions F1 | Measures F1 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| v2, no post-processing (baseline) | 3 | 0.829-0.843 | 0.760-0.793 | **0.793** (0.817 once) | 0.444 | 0.667 | 0.740 | 0.526 |
| v2 + post-processing | 3 | 0.857 | 0.802 | **0.829** | 0.857 | 0.927 | 0.740 | 0.526 |
| v3 + post-processing (new default) | 3 | 0.890 | 0.894 | **0.892** | 0.824 | 0.905 | 0.923 | 0.585 |

**Run-to-run variation.** At temperature 0 the outputs were not perfectly repeatable: the baseline's first run scored 0.817 (the number in the claim-v1 table above) and the two repeats 0.793. The difference is one item (m1-10), where the first run labelled the three tests strength/power/speed and the repeats labelled all three "performance". Once the model was warm, repeats were identical. Lesson recorded: a single run cannot separate differences of about ±0.02.

**What each change bought.** Post-processing: +0.036 F1, all from ingredients and form. Prompt v3: a further +0.063, mainly directions (0.74 → 0.92), doses and units (both 1.0) and population (0.83). v3 + post-processing is the default for `supsci bench` from now on.

**What is left.** Measures (F1 0.585) is the weakest field. Of 14 items with an effects mismatch, about half are wording differences against the gold ("reps" vs "reps during lifting", "between sets" vs "recovery between sets") or measures that restate the category ("athletic performance", "workouts", item 24 and 20), where the draft gold itself is inconsistent; the rest are real misses (m1-13 adds a muscle-mass effect; m1-19 and m1-16 use "other" for nutrient delivery and energy production; m1-26 labels sprint as performance, not speed). **No gold answer was changed during tuning.** A labelling rule for measures is settled before any further tuning, and the true score comes from the frozen set (M4).

**Thermals.** Full-GPU runs peaked at 79-83 °C, above the 80 °C pause threshold, consistent with ADR-025: long batch jobs use `--num-gpu 18`.

### Answer key fully reviewed, schema claim-v2, prompt v4 (2026-12-08)

The remaining 26 answers were reviewed by hand: all fine except item 3, where "daily regiment" had no field. Changes:

- **Schema claim-v2:** new `frequency` field ("daily", "twice daily", "per serving"); gold set for items 3, 25, 26 (daily) and 30 (per serving). Post-processing maps "per day" / "every day" to "daily".
- **Measure rule:** a measure must be more specific than the outcome, as the shortest phrase naming it. Gold changed on items 4, 5, 20, 24, 25, 26, 30.
- **Dose scoring:** mass units are compared in mg, so 5 g = 5000 mg; serving units must match exactly.
- All 30 items are now `reviewed` (provenance `human_reviewed`). Scores are not comparable with the earlier draft-gold runs.

| Run (qwen3.5:4b, full GPU) | Field precision | Field recall | Field F1 | Frequency F1 | Directions F1 | Measures F1 |
| --- | --- | --- | --- | --- | --- | --- |
| v3 + post-processing (no frequency instructions) | 0.874 | 0.886 | 0.880 | 0.00 | 0.895 | 0.634 |
| v4 + post-processing, 3 runs | 0.887-0.891 | 0.895 | 0.891-0.893 | 0.75 | 0.885 | 0.632 |
| v4 + post-processing + frequency normalisation (new default) | 0.891 | 0.900 | **0.895** | 1.00 | 0.885 | 0.632 |

Measures remain the weakest field (0.63): the model leaves measures out (m1-05, m1-06, m1-30), restates the outcome ("muscle strength" on m1-01, m1-11), or files an effect under a different outcome (m1-19 nutrient delivery as "other", m1-26 sprint as performance). Two gold measures (m1-13 "muscle endurance", m1-16 "immediate energy production") arguably break the new rule; left unchanged for now, to avoid tuning the labels. Results: `eval/results/m1/claim-v2/`.

### M2 formula-change detector precision (2026-12-08)

A detected change counts as correct if both labels are versions of the same product and the difference is a real change in the label (not a renamed line, rounding or a dropped zero row). Samples of 40 changes, stratified by type (12 added, 12 removed, 10 amount, 6 serving), judged by hand with both labels' brand, name, capture date and NIH link in view.

| Detector | Changes detected | Sample | Correct | Precision (95% Wilson) |
| --- | --- | --- | --- | --- |
| v1: consecutive labels of an NIH-linked product | 667 | `eval/data/formulation_sample_m2.csv` (seed 7) | 7 | 0.18 (0.09-0.32) |
| v2: same brand and product name only; skip differences under 2% and serving sizes in a different unit | 176 | `eval/data/formulation_sample_m2_after.csv` (seed 11) | 28 | 0.70 (0.55-0.82) |

v1's main error was cross-product pairs (27 of 40): NIH links chain a brand's product lines together, so a creatine was compared with a multivitamin. In v2 every remaining error (12 of 40) is a renamed line ("Vitamin D3" became "Vitamin D", a blend renamed) reported as one ingredient removed and another added. Matching renamed lines is the next improvement; until then every change stays `detected` and needs confirmation before it is shown.

### M3 retrieval baseline (2026-12-08)

12 creatine questions (`eval/retrieval/baseline_m3.py`), top 10 passages per mode. Relevance judged by hand at article level: an article counts if it studies the question with creatine (reviews included). 208 pooled query-article pairs, 74 relevant (`eval/retrieval/pool_m3.csv`). Precision@10 counts passages from relevant articles; pooled recall counts relevant articles found out of all relevant articles any mode found.

| Mode | Precision@10 | nDCG@10 | Pooled recall |
| --- | --- | --- | --- |
| Full-text only (English stemming, words OR-ed, `ts_rank_cd`) | 0.233 | 0.479 | 0.262 |
| Dense only (BGE-M3, exact cosine) | 0.600 | 0.765 | 0.634 |
| Hybrid (RRF, k = 60, 50 candidates each) | 0.558 | **0.801** | **0.675** |

Hybrid ranks the relevant articles highest and finds the most of them; dense alone is slightly more precise. Full-text is weak on claim sentences: every passage contains "creatine", and `ts_rank_cd` favours passages that repeat common words, so broad reviews (one on exertional rhabdomyolysis came up for 9 of 12 questions) crowd out specific ones. 12 questions and article-level labels give wide uncertainty; passage-level labels on dev and frozen sets come in M4.

### M3 end to end, 20 label claims (2026-12-09)

`eval/assess/run_m3.py`: the first 20 DSLD dev claims, each checked against its own label, through the full pipeline (qwen3.5:4b at 18 GPU layers, hybrid support and counter retrieval, 10 passages per claim). Library at run time: creatine plus the seven new ingredients (1,214 relevant articles, 30,818 chunks). Full results with traces: `eval/assess/m3_end_to_end.json`.

| Check | Result |
| --- | --- |
| Verdicts | Supported 9, Conditional support 4, Contradicted 4, Mixed 3 |
| Verdicts with a rule trace and a label version | 20 / 20 |
| Passages labelled | 200 |
| Stance labels dropped because the quote was not in the passage | 2 |
| Explanations that failed the number check | 0 |
| Median time per claim | 125 s |
| Same model choosing the verdict itself, no rules ("LLM alone") | agrees with the rule table on 9 of 20 |

These verdicts are not yet compared with labelled answers (that is M4), so this run checks the mechanics, not accuracy. Two errors are visible already:
- **A claim outside the library gets a verdict.** "Digestive Enzyme Blend for 12% Greater Protein Breakdown" came out Contradicted (V4) from three passages about protein, although no study of the enzyme blend was retrieved. The ingredient gate needs to require studies of the claimed ingredient, not only of the topic.
- **"No difference" claims are read backwards.** A label quoting a trial that found equal gains with and without the product (m1-13) came out Contradicted: passages agreeing that there was no effect were labelled as contradicting it. Claims whose direction is `no_difference` need their stance flipped or a separate rule.

The LLM-alone baseline gives a similar spread of verdicts but disagrees with the rules on 11 of 20 claims and gives no trace of why, which is the case for keeping the decision in code.

### M4 harness baselines (2026-12-09)

`supsci evaluate --suite <extraction|retrieval|verdict> --split <dev|frozen>`; results in `eval/results/<suite>/latest-<split>.json` and the `eval.run` table. Expected verdicts are `ai_drafted` (section 2.4), so these numbers are provisional until reviewed.

| Suite | Split | Result |
| --- | --- | --- |
| Retrieval, hybrid | dev (12 questions) | Recall@5 0.47, Recall@10 0.68, precision@10 0.56, nDCG@10 0.80 |
| Retrieval, dense only | dev | Recall@10 0.63, nDCG@10 0.83 |
| Retrieval, full-text only | dev | Recall@10 0.26, nDCG@10 0.28 |
| Extraction, LLM | dev (30) | field F1 0.90 (P 0.90, R 0.90) |
| Extraction, rules | dev (30) | field F1 0.68 |
| Verdict | frozen (20) | accuracy 11/20 = 0.55 (0.34-0.74); abstention recall 1/5; citation correctness 149/168 = 0.89; numeric consistency 20/20 |
| Verdict | dev (58) | accuracy 26/58 = 0.45 (0.33-0.58); abstention recall 4/13; citation correctness 427/472 = 0.90; numeric consistency 58/58 |

**Where verdicts go wrong (dev).** 11 of 29 Supported claims came out Mixed: the counter query brings in null results from small or off-target trials, and one of those per side is enough for V5. 5 of 9 Insufficient-evidence claims came out Contradicted: for claims like "creatine HCl is absorbed better" or "creatine causes hair loss", passages showing no general harm or no difference are counted as direct evidence against a claim no trial actually tested. 3 Conditional-support claims came out Contradicted for the same reason. The next tuning step (dev only) is to weigh study relevance (grade 2 vs 1) before counting a passage, and to require the contradicting studies to test the same comparison.

**Repeatability.** Retrieval and all scoring are deterministic. Two extraction runs on the same code and data differed on one field of one item (F1 0.895 vs 0.897): Ollama at temperature 0 is not bit-exact on the GPU. Requests now also fix `seed`; LLM suites are compared with a tolerance of one item.


### M5 verdict accuracy work (2026-12-10)

**Root causes (dev set only, 22 errors at the start).** About 17 errors came from evidence
selection and aggregation, not from the model misreading a sentence:
- **Evidence that did not test the claim was counted:** another outcome (aerobic fitness against a
  power claim), a combination, results after stopping creatine, another supplement.
- **Form, dose and number claims** were judged on general creatine evidence.
- **Direct evidence was missed:** it was in the library, but the claim-worded queries never found it.
- **Single null trials were read as disproof.**

**Changes**, each versioned and in its own commit:
- **Structured findings (stance v7).** The per-passage re-check now records outcome, intervention,
  result type and scope as enums. It replaces the old re-check, so there are no extra model calls.
- **Evidence gate (eligibility v2, `domain/eligibility.py`)** with a TOML outcome ontology
  (`domain/outcomes.toml`, 22 families) and reason codes:
  - `NO_MATCHING_OUTCOME`, `INTERVENTION_MISMATCH`, `CESSATION_NOT_SUPPLEMENTATION`,
    `COMPARATOR_MISMATCH`, `BETWEEN_GROUP_EFFECT_UNCLEAR`, `INCONCLUSIVE_RESULT`, `FORM_NOT_NAMED`.
  - Rejected passages are kept for display but don't count.
- **Verdict table v5.**
  - A single null trial is inconclusive.
  - Null results from meta-analyses, or sentences summing up many studies, count against the claim.
  - Harm claims ("causes cramps") are scored the other way round.
  - Form-superiority claims need a head-to-head study of that form.
  - A claim stating a form, dose or number that hasn't been tested gets Insufficient evidence
    (`FORM_NOT_ESTABLISHED`, `DOSE_NOT_ESTABLISHED`, `NUMERIC_CLAIM_UNVERIFIED`).
  - The query that found a paper no longer affects its weight.
- **Retrieval v2.** Adds an outcome-neutral query built from the ontology and a head-to-head
  query for form claims. Abstract, results and conclusion sections rank first. About 10
  passages per claim, as before.
- **Per-outcome verdicts for compound claims.** Built but off: on dev it turned supported claims
  into Mixed, because each part had too little evidence.

**Dev ablation (58 claims, labels v1).** Three-class and macro F1 from `eval/extra_scores.py`.

| Version | Exact | 3-class | Macro F1 | False Contradicted | Abstention recall |
|---|---|---|---|---|---|
| M4 baseline (stance v2, table v2) | 26 (45%) | 29 | 0.38 | 11 | 4/13 |
| Stance v5 + table v4 (reviews ×2) | 36 (62%) | 42 | 0.48 | 11 | 9/13 |
| + evidence gate, findings, table v5 | 37 (64%) | 41 | 0.49 | 6 | 11/13 |
| + retrieval v2 (**locked**) | **40 (69%)** | 44 | 0.51 | 4 | 10/13 |
| + per-outcome verdicts (rejected) | 32 (55%) | 35 | 0.48 | 3 | 10/13 |

- **Labels v2:** three dev labels were changed with the owner's approval
  (`eval/datasets/claims_creatine_v1_corrections.jsonl`): specific dose, form or number claims
  become Insufficient evidence. On labels v2 the locked version scores 41/58 (71%).
- **Not applied:** four more label changes are proposed in the same file but not applied.

**Frozen (20 claims, run once after locking; never inspected item by item):** 13/20 = 65%
(Wilson 95% interval 43–82%), up from 11/20 (baseline) and 9/20 (table v4).

| Metric | Result |
|---|---|
| Three-class | 13/20 |
| Macro F1 | 0.54 |
| False Contradicted | 1 |
| Abstention recall | 4/5 |
| Abstention precision | 4/7 |
| Citation verbatim | 128/139 shown quotes (92%) |

**The 75% target was not met.** The interval still includes 75%, but 20 claims cannot show it.

**Remaining dev errors:**
- compound claims (m1-15, m1-19, m1-20);
- testability calls (c22, m1-13);
- form claims where the head-to-head paper still isn't retrieved (c13, m1-27);
- interaction claims (caffeine with creatine);
- about four questionable reference labels.

**Cost.** The same model calls per claim as before; one structured-finding call replaces the old
re-check. With the answer cache, a full dev re-run after a rule change takes about 5 minutes. GPU
runs paused at 78°C and resumed at 68°C throughout.

**Next:**
- a fresh, human-reviewed test set of about 60 claims;
- fix the retrieval of head-to-head form studies;
- per-outcome verdicts that pull evidence for each part separately.
