# Evaluation

Two suites, run with `uv run supsci evaluate --suite <rag|retrieval> --split <dev|heldout>`.
Each run writes `eval/results/<suite>/<date>-<commit>-<split>.json` and `latest-<split>.json`
(scores with counts and 95% Wilson intervals, dataset hash, commit, model) and a row per item in
`eval.run` / `eval.item_result`. The earlier verdict benchmark is archived in
[archive/evaluation-verdict-engine.md](archive/evaluation-verdict-engine.md) and
`eval/archive/verdict-engine/`; it is not comparable with these results.

## RAG suite: factual questions about papers

**Dataset** `eval/datasets/rag_factual_v1.jsonl`, built by
`eval/datasets/build_rag_factual_v1.py`. 39 questions over 11 papers covering all eight
supplements:

- 31 answerable questions (participants, doses, duration, methods, outcomes, one bibliographic
  question). Each has the expected answer, the supporting passage copied verbatim from the paper,
  and its location (section). The build script checks every passage word for word against the
  stored text and fails if one is missing.
- 5 questions whose answer is not in the stored text (income, price, funding; checked by keyword
  search over all passages of those papers).
- 3 out-of-scope questions (efficacy, advice, which study is right).

Questions and answers were drafted by Claude from the papers' text and each supporting passage
was verified automatically against the source; they have not been independently reviewed by a
second person. **Splits:** 18 dev items (used while building the prompt and checks) and 21
held-out items (hash committed in `frozen_hashes.json`; run once, after the prompt was fixed).

**Metrics** (answerable questions unless stated):

| Metric | Definition |
| --- | --- |
| Factual accuracy | Status `answered` and the answer matches the expected answer: every number in it appears in the answer (number words count) and at least 60% of its other content words do (4-letter stems). Every item was also read by hand. |
| Retrieval hit rate | The supporting passage is among the passages given to the model (k ≤ 8 passages + bibliographic record). |
| Grounding correctness | A displayed (verified) quote comes from a passage that contains the supporting passage. |
| Displayed quote verbatim | Displayed quotes re-checked independently against their source passage. |
| Model quote verbatim | All quotes the model wrote, before filtering. |
| Unanswerable declined | Not-stated and out-of-scope items not answered (also reported separately). |

**Results**

| Metric | Dev | Held-out |
| --- | --- | --- |
| Factual accuracy | 15/15 | 14/16 (88%) |
| Retrieval hit rate | 15/15 | 14/16 |
| Grounding correctness | 15/15 | 12/16 |
| Displayed quotes verbatim | 29/29 | 28/28 |
| Model quotes verbatim | 29/29 | 28/29 |
| Not stated → "could not be established" | 2/2 | 3/3 |
| Out of scope declined | 1/1 | 2/2 |

All results are from Qwen 3.5 4B locally (temperature 0, seed 0). With 15–16 answerable items per
split, one item is about six percentage points: treat the rates as indications.

**What changed during development (dev only).** The first dev run scored 12/15. Three changes
followed: numbers in an answer may come from the cited passage, not only from the quote (a
correct answer "24 volunteers in two groups of 12" was withheld because the quote contained only
24); the scoring rule matches word stems ("12-week" vs "weeks"); and one over-specified expected
answer was corrected ("Six healthy young men" → "Six" for "How many participants took part?").

**Held-out failures, read by hand.**

- f05 (sprint test): the answer ("six sprints on a non-motorised treadmill") left out the 10 s
  duration; the abstract passage that states it was not retrieved. Scored wrong.
- f19 (journal): the model quoted "Journal: Pharmaceutics", two words, below the three-word
  minimum, so the correct answer was withheld. After the held-out run, quotes from the
  bibliographic record were allowed at two words; the same question now answers correctly. The
  held-out figures above are from before that fix.
- f07: correct answer, but the quote came from another passage that states the same doses, so
  grounding (as defined) fails although the answer is supported.
- f09, f31 grounding misses are of the same kind; the answers are correct.
- u04 was declined because the model's JSON did not validate; the outcome is right, for the
  wrong reason.

Targets were about 90% for accuracy and 100% for displayed quotes. Displayed quotes met 100%
(57/57); held-out accuracy was 88% (14/16), and 15/16 with the bibliographic-quote fix.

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
