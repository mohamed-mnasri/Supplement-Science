# M2 lesson: getting real data in, safely and repeatably

M2 fills the database with real creatine data: product labels from the NIH supplement label database (DSLD) and research articles. Before any code, here are the ideas it rests on. Each one answers a simple question: *what could go wrong when a program copies data from someone else's server?*

## 1. Calling a public API politely

An **API** (application programming interface) is a web address that answers programs instead of people. Ask `https://api.ods.od.nih.gov/dsld/v9/label/43261` and you get the label of one creatine product as **JSON** (text made of names and values, like `{"brandName": "BPI Sports"}`) instead of a web page.

The NIH runs this for free, and the rules for using it are not written down. So we behave like a good guest:

- **Throttling:** wait a moment between requests (we start with half a second) so we never flood their server.
- **Retry with backoff:** servers sometimes fail for a second (a timeout, a "503 busy"). Instead of giving up, we try again after 1 s, then 2 s, then 4 s... (**exponential backoff**). A little random extra wait (**jitter**) stops many retries from arriving at the same moment.
- **Give up cleanly:** after a few tries, the record is written down as failed and the run moves on (see section 4).

How we find the creatine labels: the search endpoint `search-filter?q=creatine` says 3,957 labels match. The plan takes about 500 of them (the best search matches), enough for the creatine slice and small enough for the laptop.

## 2. Raw data vs cleaned data

A label as DSLD sends it is messy: amounts like "5 g", "5,000 mg" or "1 scoop", names like "Creatine (Form: as Creatine HCl)". Two tempting mistakes:

- Clean it while downloading. If the cleaning rule has a bug, the original is gone and you must download everything again.
- Never clean it. Then every later step has to deal with the mess.

The fix is **layers** (ADR-012):

| Layer | What it holds | Who writes it |
| --- | --- | --- |
| `raw` | Exactly what the source sent, one row per record, never edited | our ingest job (Python) |
| `staging` | Same records, with proper columns and types | dbt |
| `intermediate` | Cleaned and joined: units converted, names matched | dbt |
| `core` | The tables the app reads: products, label versions, ingredients | dbt |

If a cleaning rule changes, we just rebuild the layers above `raw`. Nothing needs downloading again.

## 3. Idempotent: running twice gives the same result

A job is **idempotent** when running it again changes nothing that already happened. That matters because jobs *will* run twice: you rerun after a crash, or the daily schedule repeats.

The tool for this is a **content hash**. A hash function (we use SHA-256) turns any text into a short fingerprint, like `9f2c…`. The same text always gives the same fingerprint, and changing a single character gives a completely different one. For each label we compute the hash of its JSON (with the keys always in the same order) and store it next to the record:

- same label ID, same hash: we have this exact version already, so we only note "seen again today" (`last_seen_at`);
- same label ID, new hash: the label changed, so we add a **new row** and keep the old one (an audit trail, and later the basis for detecting formulation changes);
- new label ID: we add it.

So a second run adds zero rows when nothing changed. M2's acceptance test checks exactly that, with counts.

## 4. Jobs that survive crashes

A run of 500 labels takes a few minutes. If the laptop sleeps halfway, we don't want to start over or fetch anything twice. So each run is written down in the database:

- `app.job_run`: one row per run (which job, when, status, counts at the end).
- `app.work_item`: one row per thing to do (here, one label ID), with a status: pending, done, failed.
- `app.failed_record`: the error and the record, for anything that could not be processed. One bad label never stops the whole run.

A worker takes the next pending item with `SELECT ... FOR UPDATE SKIP LOCKED`. In plain words: "lock one pending item for me, and skip any item someone else has already locked". Two workers can then never pick the same item, and a crashed run is resumed by simply starting it again: the done items are skipped. Each item also gets a **lease** (a time limit). If a worker dies holding an item, the lease runs out and another worker takes it over.

## 5. dbt models

**dbt** turns SQL `SELECT` statements into tables. You write a file `stg_dsld_label.sql` containing a query over `raw`; dbt creates the table and runs it in the right order (staging before intermediate before core, because each model says which ones it reads from). It also runs **tests** written in a few lines of YAML: "this column is unique", "never null", "only these values allowed", "every ingredient points at a label that exists". The seeds (small CSV tables in the repository, like the unit conversion table) are loaded by dbt too.

## 6. Chunking (for the articles, later in M2)

An article is too long to embed as one vector: the vector would blur twenty topics into one. So we cut it into **chunks** of a few hundred words, embed each chunk, and search chunks. Cutting carelessly (every 500 words) splits sentences and tables in the middle. Research articles come as **JATS XML**, which marks sections (methods, results), paragraphs and tables, so we cut along those marks. Your part is choosing the chunk size after looking at real chunks.

## What we build in M2, part 1

1. A small DSLD client: throttling, retry with backoff and jitter.
2. A database migration: `raw.dsld_label` (payload, content hash, first and last seen) and the three job tables.
3. The `supsci ingest-labels` command, run twice to show the second run adds nothing.

## What happened when we ran it (2026-12-08)

| Run | Result | Time |
| --- | --- | --- |
| 1st | 500 labels inserted, 0 retries | 4 min |
| 2nd, straight after | 488 unchanged, **12 failed**: the NIH server answered "429 Too Many Requests" 153 times | 17 min |
| 3rd, after the fix | **500 unchanged, 0 new rows, 0 failed**, 3 retries | 50 min |

The table still holds exactly 500 rows for 500 labels: the second and third runs added nothing, which is the idempotency test M2 asks for.

The interesting part is the second run. The DSLD rate limit is not written down anywhere, and we found it by hitting it. Two right reactions, both now in `src/supsci/sources/http.py`:

1. **When the server says "too many requests", slow down for the rest of the run** (double the wait between requests, up to 5 s) and respect its `Retry-After` header if it sends one.
2. **Speed back up gradually** once things go well (after 20 successes in a row, a quarter of the way back to normal). The 3rd run was missing this, so after three early 429s it crawled at 4-5 s per request for 50 minutes. That's fixed and tested now.

Notice also what *didn't* happen: the 12 refused labels didn't crash the run. They went to `app.failed_record` with the error, and the other 488 carried on. That's section 4 working.
## Part 2: from raw JSON to clean tables (dbt)

Now dbt reads `raw.dsld_label` and builds tables anyone can query with plain SQL. You can see the files in `dbt/`:

| Step | Files | What it does |
| --- | --- | --- |
| Seeds | `dbt/seeds/*.csv` | Small lookup tables kept in the repository: units (mg, Gram(s), mcg and how to convert them to mg), serving units ("Veg. Capsule(s)" means capsule), ingredient synonyms (which DSLD groups count as creatine) and creatine forms ("Con-Cret" is creatine HCl) |
| Staging (views) | `models/staging/stg_dsld__*.sql` | Unpack the JSON into columns: one row per label version, per ingredient line (including lines nested inside blends), per statement, per serving size. `contacts` is never selected, so personal data stays in `raw` |
| Core (tables) | `models/core/*.sql` | What the app reads: `core.label_version`, `core.label_ingredient` (with `amount_mg`), `core.label_statement` |
| Tests | `models/core/schema.yml`, `macros/tests.sql` | 24 checks run on every build: IDs unique and present, every ingredient points to a label that exists, only known units and serving units, amounts in mg between 0 and 200 g, exactly one current version per label |

Run it yourself: `uv run supsci dbt build`. It takes about 4 seconds and should end with `PASS=35 ERROR=0`.

**What the data looks like now** (500 labels):

- 490 of the 500 labels list creatine, in 662 ingredient lines. The typical amount per serving: median 5,000 mg (10% of lines are at 750 mg or less).
- 1,801 ingredient lines are in mass units and convert to mg. 450 are "NP" (not provided): the amount is hidden inside a proprietary blend, a real limit of these labels that we keep visible (`amount_disclosed = false`) instead of guessing. 137 are calories, 12 IU, 3 "equivalents" (mg NE and so on), and none of those is converted.
- Creatine forms found: monohydrate (352 lines), HCl (93), magnesium chelate (31), citrate (24) and 10 others. 46 lines just say "Creatine".
- 2,160 "General Statements": the marketing text where claims live, ready for the claim extractor from M1.

**Checking the conversion (M2 acceptance):** `eval/data/check_units.py` picks 100 random ingredient lines and recomputes each amount straight from the raw JSON in Python, separately from the dbt SQL. Result: **0 disagreements in 100** (71 converted to mg, 29 correctly left empty: hidden blends, calories, "less than" amounts). The sheet is `eval/data/unit_check_m2.csv` if you want to look through it yourself.

Two things the first build caught, fixed in the seeds: a unit written as the word "None" (with amount 0, which really means not provided), and creatine forms I hadn't listed (citrate, phosphate, malate, and "Magna Power" with a space). This is why seeds live in plain CSV files: fixing a mapping is a one-line change, and dbt rebuilds everything in seconds.
## Warm-up questions

1. Why do we keep `raw` exactly as the source sent it, even though it's messy?
2. A label's JSON is identical except that one ingredient amount changed from 5 to 6. What happens to its content hash, and what does the ingest job do?
3. What could go wrong if two workers took the same work item at the same time? Which SQL clause prevents it?
4. Why add random jitter to retry waits?

## Your part in M2 (queued)

1. **Review the unit table** dbt/seeds/units.csv against the 100-line check sheet eval/data/unit_check_m2.csv, then **write a Python function** 	o_mg(amount, unit) in src/supsci/domain/units.py that gives the same answers (mg, g, mcg convert; IU, calories and NP return None), with a test.
2. **Write one dbt test.**
3. **Decide the chunk size** with me, after looking at real chunks.
