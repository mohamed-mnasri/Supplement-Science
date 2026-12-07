# Evaluation

Phase 5 proposal, 2026-12-07. Status: **approved with the plan 2026-12-07.** The areas, baselines and metrics per area are in [architecture.md](architecture.md) section 8; this document says how the datasets are built, how each metric is computed and how results are reported. The harness itself is built in milestone M4 ([plan.md](plan.md)).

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
| `human_reviewed` | Drafted by Claude or a script, checked and corrected by Mohamed | Yes |
| `independent` | Taken from an independent source (for example an ODS fact-sheet conclusion, or a meta-analysis result) and checked by Mohamed | Yes |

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

### 2.4 Labelling guide (written in M4)

The guide fixes, with examples: what counts as an assessable claim; how to fill each structured field and when to leave it unknown; relevance grades (0 off-topic, 1 related but not about this claim, 2 directly tests this claim); stance labels (supports, contradicts, inconclusive, indirect, irrelevant); how to pick the expected verdict from the rule table. Changes to the guide bump `guide_version`.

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

Small sets give wide uncertainty, so every rate is reported with its count (for example 41/50) and a 95% Wilson interval. Differences between systems on the same items use a paired bootstrap; a technique is adopted only if its gain holds across the interval, or if Mohamed accepts a smaller gain for a stated reason.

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

Not set. Provisional numbers from scope (85% Recall@10, 85% extraction F1, 95% citation correctness) are reviewed after M4 baselines, and the approved targets are recorded here with the date and dataset version.

## 6. Reporting

- `eval/results/<suite>/<date>-<commit>.json`: scores, counts, intervals, dataset hash, model, prompt and code versions.
- `eval/results/latest.md`: generated table of the latest scores per suite; the README links to it.
- Each milestone PR quotes its results from these files.

## 7. Results

### M1 model benchmark, 2026-12-07

Development benchmark, not the frozen set. Dataset `eval/bench/m1_claims.jsonl`: 30 creatine claims (24 real DSLD label statements, 6 written), gold answers drafted by Claude and **not yet reviewed by Mohamed** (`review_status: draft`), so every number below is provisional. Raw outputs in `eval/results/m1/`. Laptop: RTX 2060 6 GB, Ollama 0.40.17, temperature 0, schema `claim-v0`.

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

**Explanations.** Each model wrote two-sentence explanations of three claims in English, Arabic, French and Japanese (`explanations` in each result file), waiting for Mohamed's review of English and Arabic (ADR-009). French and Japanese checks come in M7.

**Answer-key review → schema claim-v1, prompt v2 (current).** Mohamed reviewed four items and found real gaps: item 6 states its dose as "2 tablets"; item 10 needs the specific measures (bench press, vertical jump, 100 yard dash); items 15 and 27 claim "no side effects" / "no bloating", which one direction per claim could not express. Schema `claim-v1` therefore has a list of effects, each with its own outcome, specific measure and direction, plus serving units (tablet, capsule, scoop, serving). Items 6, 10, 15 and 27 are `reviewed`; 26 are still `draft`. Effects are scored three ways: outcome categories, outcome + direction, and measures. The task is harder, so scores are lower than v1 and not comparable with it. Earlier runs are kept in `prompt-v0/` and `prompt-v1/`.

| Model | Valid JSON | Field precision | Field recall | Field F1 | Outcomes F1 | Directions F1 | Measures F1 | Median latency | Peak GPU |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| qwen3.5:4b | 30/30 | 0.843 | 0.793 | 0.817 | 0.922 | 0.784 | 0.684 | 5.27 s | 77 °C |
| phi4-mini | 30/30 | 0.812 | 0.839 | 0.825 | 0.876 | 0.781 | 0.550 | 4.34 s | 79 °C |
| qwen3.5:2b | 30/30 | 0.726 | 0.733 | 0.729 | 0.828 | 0.727 | 0.304 | 4.28 s | 81 °C |

On the four reviewed items: both qwen3.5:4b and phi4-mini got items 10, 15 and 27 mostly right; on item 6 qwen3.5:4b took the comparison's "5 g" as the dose, while phi4-mini found "2 tablets" but invented a strength effect and, on item 27, a "creatine HCl" form and a 0.25 g dose. qwen3.5:4b and phi4-mini are now close (F1 within 0.01); qwen3.5:4b keeps slightly higher precision and is clearly better at specific measures; qwen3.5:2b falls behind on the harder schema.

**Not yet done:** BGE-M3 via Ollama vs the reference implementation (needs a download, waiting for approval).