# Evaluation

Two suites, run with `uv run supsci evaluate --suite <rag|retrieval> --split <dev|heldout|fresh|all>`.
Each run writes `eval/results/<suite>/<date>-<commit>-<split>.json` and `latest-<split>.json`
(scores with counts and 95% Wilson intervals, dataset hash, commit, model) and a row per item in
`eval.run` / `eval.item_result`. The earlier verdict benchmark is archived in
[archive/evaluation-verdict-engine.md](archive/evaluation-verdict-engine.md) and
`eval/archive/verdict-engine/`; it is not comparable with these results.

## RAG suite: factual questions about papers

**Dataset** `eval/datasets/rag_factual_v2.jsonl`, built by `eval/datasets/build_rag_factual_v2.py`:
the 39 v1 questions over 11 papers (unchanged, hash still frozen) plus 12 fresh questions over 6
papers not used before, written after all fixes and run once.

| Split | Items | Answerable | Not stated | Out of scope | Use |
| --- | --- | --- | --- | --- | --- |
| dev | 18 | 15 | 2 | 1 | building the prompt and checks |
| held-out | 21 | 16 | 3 | 2 | run once per version, not tuned on |
| fresh | 12 | 10 (2 multi-paper) | 1 | 1 | new papers, run once after the fixes |

- Each answerable item has the expected answer and the supporting passage(s) copied verbatim from
  the stored text; the build script fails if a passage is not found word for word.
- **Labels are AI-drafted.** Claude wrote the questions and answers from the papers; passages are
  machine-verified, not reviewed by a second person. Result files therefore carry
  `provisional: true`.
- **Dev and held-out share papers** (the same 11). Held-out questions are new, but the papers
  were seen during development; the fresh split is the only one on unseen papers.

**Metrics** (answerable questions unless stated):

| Metric | Definition |
| --- | --- |
| Factual accuracy (automatic) | Status `answered`; every expected quantity appears with the same unit and in the same order; for two-group items, each value follows its group's name; no negation the expected answer lacks; at least 60% of other content words (4-letter stems). |
| Factual accuracy (manual) | Each answer read against its passage by hand (below). |
| Retrieval hit rate | Every supporting passage is among the passages given to the model. |
| Cites labelled passage | Every supporting passage lies inside a source the answer cites. This is passage overlap, not a semantic check; renamed from "grounding correctness". |
| Extractive fallback | Answers shown as verified quotes because the paraphrase had an unsupported number, unit, word or negation. |
| Displayed quote verbatim | Displayed quotes re-checked independently against their sources. |
| Model quote verbatim | All quotes the model wrote, before filtering. |

**Results after the review fixes** (rag-v2, commit fbbe71f, one consolidated run of all 51
items, Qwen 3.5 4B locally, temperature 0, seed 0):

| Metric | Dev | Held-out | Fresh | All |
| --- | --- | --- | --- | --- |
| Factual accuracy, manual | 15/15 | 14/16 | 8/10 | 37/41 (includes dev) |
| Factual accuracy, automatic | | | | 33/41 (80%) |
| Retrieval hit rate | | | | 37/41 |
| Cites labelled passage | | | | 35/41 |
| Extractive fallback | | | | 18/41 (44%) |
| Displayed quotes verbatim | | | | 64/64 |
| Model quotes verbatim | | | | 64/65 |
| Not stated → "could not be established" | 2/2 | 3/3 | 1/1 | 6/6 |
| Out of scope declined | 1/1 | 2/2 | 1/1 | 4/4 |

**Questions not used during development** (held-out + fresh, 26 answerable): automatic accuracy
21/26, manual accuracy 22/26, retrieval hit rate 22/26, labelled passage cited 20/26. Report
these three accuracy-related figures together; the "all" column includes the 15 dev questions
the prompt was built on. The manual assessment was done by the same AI that drafted the
reference answers and has not been reviewed by another person.

**Manual review.** Wrong or incomplete: f05 (six sprints on the non-motorised treadmill are
quoted, the 10 s duration is not; the passage stating it was not retrieved), f26 (participant's
age: "could not be established" although the passage was retrieved), n09 and n10 (both
multi-paper questions: "could not be established"; the labelled passages were not among the
balanced sources). The automatic scorer marked five correct answers wrong: f09 and f30 (the
extractive quotes contain an unrelated "not"), f15 (the expected answer also lists 13 sessions;
"30 days" answers the question), f16 ("eleven completed" vs the label "11 of 12") and f31 (the
answer puts the value before "control group", the scorer looks after it). It marked f05 correct.

**Original held-out run (PR 25, rag-v1, before these fixes).** Accuracy 14/16 (wrong: f05,
f19), retrieval 14/16, labelled passage cited 12/16 (misses f05, f07, f19, f23; the earlier
text named f09 and f31 by mistake), displayed quotes 57/57. That version could show a
paraphrase with numbers not in its quotes; the 18 extractive answers above are where rag-v2
refused to.

**Remaining limitations.** A paraphrase built only from words in the quotes can still recombine
them wrongly; a real quote can be beside the point; the extractive fallback is often long;
multi-paper questions are weak (0/2); 41 answerable items give intervals about ±10 points.

## Retrieval suite

`eval/datasets/retrieval_creatine_v0.jsonl`: 12 creatine questions with AI-drafted article
judgements (provisional). Latest dev run, article level:

| Mode | Recall@5 | Recall@10 | nDCG@10 |
| --- | --- | --- | --- |
| Full text | 0.159 | 0.273 | 0.298 |
| Dense (BGE-M3) | 0.491 | 0.634 | 0.833 |
| Hybrid (RRF) | 0.432 | 0.668 | 0.776 |

Hybrid has the best recall@10; dense alone ranks the top results slightly better. The corpus
grew after the judgements were written, so 5 hybrid results were unjudged (counted as not
relevant).
