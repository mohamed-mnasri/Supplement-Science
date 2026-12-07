# Learning log

One line per thing Mohamed writes or explains, and per quiz gap found. Queued items wait for when he has time.

## Queued

| Milestone | Your part | Type | Where |
| --- | --- | --- | --- |
| M0 | Explain each line of the `supsci-postgres` service in `compose.yaml` (image, ports, volume, environment, healthcheck) | Explain | [lesson](learning/01-m0-skeleton.md#your-part-in-m0-queued-for-when-you-are-back) |
| M0 | Try `docker compose down` then `up -d`: is the data still there? What changes with `down -v`? | Try it | same |
| M0 | Answer the 4 warm-up questions in the M0 lesson | Quiz | same |
| M1 | Check the remaining 26 gold answers in `eval/bench/m1_claims.jsonl` (items 6, 10, 15, 27 done) | Review | [lesson](learning/02-m1-models.md#your-part-in-m1-queued) |
| M1 | Explain `score_fields` in `src/supsci/llm/bench.py`; decide: should "5 g" and "5000 mg" count as the same dose? | Explain + decide | same |
| M1 | Read the Arabic and English explanations each model wrote and say which reads best | Review | `eval/results/m1/*.json` |
| M1 | Answer the 4 warm-up questions in the M1 lesson | Quiz | same |
| M1 | Decide a rule for "measure" (null when it restates the category? shortest or full phrase?) using items 4, 5, 20, 24, 30 | Decide | [lesson](learning/02-m1-models.md#your-part-in-m1-queued) |
| M1 | Explain what `src/supsci/llm/postprocess.py` does and why it is code, not prompt | Explain | same |

## Done

| Date | Milestone | Topic | What Mohamed did | Gap found |
| --- | --- | --- | --- | --- |
| 2026-12-07 | M1 | Answer-key review | Found 4 errors in the gold answers: a dose given as "2 tablets" (6), missing specific measures (10), "no side effects" (15) and "no bloating" (27) not captured | The schema could not express several effects with different directions: led to claim-v1 (effects list, measures, serving units) |
