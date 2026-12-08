# Learning log

One line per thing Mohamed writes or explains, and per quiz gap found. Queued items wait for when he has time.

## Queued

| Milestone | Your part | Type | Where |
| --- | --- | --- | --- |
| M0 | Explain each line of the `supsci-postgres` service in `compose.yaml` (image, ports, volume, environment, healthcheck) | Explain | [lesson](learning/01-m0-skeleton.md#your-part-in-m0-queued-for-when-you-are-back) |
| M0 | Try `docker compose down` then `up -d`: is the data still there? What changes with `down -v`? | Try it | same |
| M0 | Answer the 4 warm-up questions in the M0 lesson | Quiz | same |
| M1 | Explain `score_fields` in `src/supsci/llm/bench.py` in your own words (5 g = 5000 mg now applied; say if you disagree) | Explain | [lesson](learning/02-m1-models.md#your-part-in-m1-queued) |
| M1 | Read the Arabic and English explanations each model wrote and say which reads best | Review | `eval/results/m1/*.json` |
| M1 | Answer the 4 warm-up questions in the M1 lesson | Quiz | same |
| M1 | Explain what `src/supsci/llm/postprocess.py` does and why it is code, not prompt | Explain | same |
| M1 | Look at the measures of m1-13 ("muscle endurance") and m1-16 ("immediate energy production"): keep, or null under the new rule? | Review | `eval/bench/m1_claims.jsonl` |
| M2 | Answer the 4 warm-up questions in the M2 lesson (raw layer, content hash, SKIP LOCKED, jitter) | Quiz | [lesson](learning/03-m2-data.md#warm-up-questions) |
| M2 | Review `dbt/seeds/units.csv` against `eval/data/unit_check_m2.csv`, then write `to_mg(amount, unit)` in `src/supsci/domain/units.py` with a test | Review + write code | same |
| M2 | Write one dbt test, e.g. creatine per serving between 100 mg and 25 g (see `dbt/models/core/schema.yml`) | Write code | same |
| M2 | Decide the chunk size after looking at real chunks | Decide | same |
| M2 | Spot-check 40 screening decisions (20 kept, 20 dropped): write ok or wrong for each | Review | [sheet](learning/m2-screening-check.md) |
| M2 | Confirm or reject 30-50 detected formula changes (`core.formulation_change`), so we can measure the detector's precision | Review | same |

## Done

| Date | Milestone | Topic | What Mohamed did | Gap found |
| --- | --- | --- | --- | --- |
| 2026-12-08 | M1 | Answer-key review, round 2 | Reviewed the remaining 26 answers: all fine except m1-03, where "daily regiment" was missing | The format had no field for how often: led to claim-v2 with `frequency` (items 3, 25, 26, 30). Measure rule and 5 g = 5000 mg applied from the recommendations on the sheet |
| 2026-12-07 | M1 | Answer-key review | Found 4 errors in the gold answers: a dose given as "2 tablets" (6), missing specific measures (10), "no side effects" (15) and "no bloating" (27) not captured | The schema could not express several effects with different directions: led to claim-v1 (effects list, measures, serving units) |
