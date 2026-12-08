# Where we are: a plain-language guide

Written 2026-12-07, after Phase 4. Read time about 25 minutes. No code needed.

This guide explains what Supplement Science is, how a RAG system works, what every tool on your laptop is for, and what was decided so far and why. Each section ends with a few questions. Try to answer them out loud or in writing before moving on; we will go through your answers together.

---

## 1. The project in one minute

A supplement label says something like *"Creatine HCl: 189% better absorption, builds strength faster"*. Our app takes a claim like that and answers four questions:

1. **What exactly is being claimed?** Which ingredient, how much, for whom, for how long, and what result.
2. **What does the label actually contain?** Which form, how many milligrams per serving.
3. **What does published research say?** Studies that support the claim, and studies that contradict it.
4. **Does that research even apply to this product?** For example, a study that used 5 g of creatine monohydrate a day in trained men says little about a product with 750 mg of creatine HCl.

The answer is a **verdict** (Supported, Conditional support, Mixed, Contradicted, Insufficient evidence, Unable to assess), always with the sources it used, so anyone can check it.

It is not medical advice: it summarises evidence, it never tells a person what to take.

**Check yourself**
- In your own words, why is "a study found creatine works" not enough to say *this product's* claim is true?
- What is the difference between "no evidence was found" and "the evidence says it does not work"?

---

## 2. What RAG is, from zero

### 2.1 The problem with asking an AI directly

A large language model (**LLM**) such as ChatGPT or our local `qwen3.5:4b` is a program trained on huge amounts of text to predict the next word. It writes fluent answers, but:

- it only knows what was in its training text, which is old and unverified;
- it cannot tell you *where* a fact came from;
- when it does not know, it often makes something up that sounds right (a **hallucination**).

For a project about evidence, that is unacceptable.

### 2.2 The fix: look things up first, then answer

**RAG** stands for **Retrieval-Augmented Generation**:

1. **Retrieval:** search our own library of trusted documents for the passages most relevant to the question.
2. **Augmented:** paste those passages into the instructions given to the LLM.
3. **Generation:** the LLM writes its answer *from those passages*, and cites them.

Think of an open-book exam. Without RAG the model answers from memory; with RAG it answers with the right pages open in front of it, and has to point to the page.

### 2.3 The two halves of every RAG system

```
 OFFLINE (done in advance, as batch jobs)          ONLINE (when a user asks)

 documents ──► clean ──► split into chunks          question
                              │                         │
                              ▼                         ▼
                        turn each chunk           turn question
                        into numbers               into numbers
                        (embedding)                (embedding)
                              │                         │
                              ▼                         ▼
                        store in database ◄──── find the closest chunks
                                                        │
                                                        ▼
                                              LLM reads chunks + question
                                                        │
                                                        ▼
                                              answer with citations
```

### 2.4 Key words, defined

| Word | Plain meaning |
| --- | --- |
| **Corpus** | The library of documents we search. For us: open-access research articles. |
| **Chunk** | A piece of a document small enough to be useful on its own, about one or two paragraphs. We search chunks, not whole papers, because a 15-page paper is mostly irrelevant to any one question. |
| **Embedding** | A list of numbers (for us, 1,024 numbers) that represents the *meaning* of a piece of text. Texts with similar meaning get similar lists. |
| **Embedding model** | The program that turns text into an embedding. Ours is **BGE-M3**. It is not a chat model; it only produces numbers. |
| **Vector** | Another name for that list of numbers. A "vector database" stores them and finds the closest ones quickly. |
| **Similarity** | How close two vectors are. We use **cosine similarity**: 1 means same direction (same meaning), 0 means unrelated. |
| **Full-text search** | Classic keyword search, like a search box that matches words. Good at exact terms ("beta-alanine"), bad at synonyms. |
| **Hybrid search** | Running keyword search and vector search together and merging the two result lists. Each covers the other's blind spots. |
| **Prompt** | The instructions and text we send to the LLM. |
| **Grounded** | An answer is grounded when every statement in it comes from the retrieved passages. |

### 2.5 An everyday picture of embeddings

Imagine placing every sentence on a giant map where nearby sentences mean similar things. "Creatine increases strength" and "creatine supplementation improved 1-RM bench press" end up close together, even though they share few words. "Creatine kinase as a marker of muscle damage" lands somewhere else, even though it contains the word *creatine*. An embedding is just the coordinates of a sentence on that map, in 1,024 dimensions instead of 2.

Because BGE-M3 is **multilingual**, an Arabic or Japanese question lands near English passages that mean the same thing. That is how one English library can answer questions in four languages.

### 2.6 What makes our RAG "advanced"

A basic RAG demo retrieves a few chunks and lets the LLM write an answer. Ours adds:

- **Structured claims:** the user's sentence is first turned into fields (ingredient, dose, duration, population, outcome), so searching and comparing is precise.
- **Contradiction-aware retrieval:** for every claim we also search for studies that found *no effect* or the opposite, and keep room for them in the results, so supportive papers cannot crowd them out.
- **Rules decide, the LLM explains:** the LLM labels each passage (supports, contradicts, ...) and writes the explanation, but plain Python code applies a fixed rule table to pick the verdict. Numbers (doses, conversions) are always computed by code, never by the LLM.
- **Evaluation:** a frozen test set with known answers, so every change is measured instead of guessed.

**Check yourself**
- Why do we split papers into chunks instead of embedding whole papers?
- Give one example where keyword search would win over vector search, and one where vector search would win.
- Why should the LLM not be the one that decides the verdict?

---

## 3. Our data: where the knowledge comes from

| Source | What it gives us | Why this one |
| --- | --- | --- |
| **DSLD** (NIH Dietary Supplement Label Database) | Supplement labels: ingredients, amounts, serving sizes, the marketing statements printed on the label, and links between versions of the same product | Free, official, public domain (CC0), has an API |
| **PubMed / E-utilities** | Search over research article metadata (titles, abstracts, IDs) | Free official search for biomedical research |
| **PMC Cloud** (PubMed Central open-access copies on AWS) | Full text of open-access articles | Free, and each article states its licence |
| **Crossref** | Which articles were retracted | Free API |

**Licences matter.** We only store and show the full text of articles licensed **CC BY** or **CC0**, which allow reuse with credit. That is about a quarter to a half of all trials, depending on the ingredient. For the rest we keep only metadata, and the app says "not retrieved", never "refuted".

**What Phase 1 found (real samples, not guesses):** DSLD holds more real marketing claims than expected; NIH links labels of the same product, which makes formulation history possible; units are messy (`mg`, `Gram(s)`, `grams`...), so cleaning them is real work; open-access research exists for all eight ingredients, including studies that found no effect.

**Check yourself**
- Why can we not just download every paper about creatine?
- What does the app say when the relevant studies exist but are not open access?

---

## 4. The pieces of the system, one by one

Here is how the tools on your laptop map onto the RAG picture from section 2.3.

```
            ┌───────────────────────── Your laptop (Windows) ─────────────────────────┐
            │                                                                         │
 DSLD, PMC ─┼─► Python jobs ──► PostgreSQL + pgvector ◄── Python API + web page ◄─── you
            │      │              (all data, all vectors)        │                    │
            │      └──────────────► Ollama ◄─────────────────────┘                    │
            │                  (qwen3.5:4b + bge-m3, on the GPU)                      │
            │                                                                         │
            │   Docker Desktop runs Postgres, the API and the jobs in containers.     │
            │   Later, kind runs them as a small Kubernetes cluster, built by         │
            │   Terraform.                                                            │
            └─────────────────────────────────────────────────────────────────────────┘
```

### Python (3.13, managed by uv)
All our own code: fetching data, cleaning it, chunking, calling the models, retrieval, verdict rules, the web API. **uv** installs the right Python version and the right library versions for this project only, so nothing clashes with other projects or your system Python.

### PostgreSQL + pgvector
**PostgreSQL** is a database: tables of rows, queried with SQL. **pgvector** is an add-on that lets one column hold embeddings and find the nearest ones. Putting labels, articles, chunks, vectors, claims and verdicts in one database means one query can say "find chunks close to this claim, *but only* from human trials that are not retracted", which is hard when vectors live in a separate system.

### Ollama with qwen3.5:4b and bge-m3
**Ollama** is a free program that runs AI models locally and answers over a small web address (`localhost:11434`).
- **qwen3.5:4b** is the LLM: 4 billion parameters, compressed to about 3 GB so it fits on your 6 GB graphics card. It extracts structured claims, labels passages and writes explanations. It was tested against two other models in M1 and chosen (ADR-025) because it invents the fewest facts.
- **bge-m3** is the embedding model from section 2.4. In M1 we checked that Ollama's copy gives the same vectors as the original (similarity 0.9999 or higher in all four languages).
Running locally means zero cost and no data leaves the laptop. The trade-off: a 4B model is much less capable than big cloud models, which is one more reason code, not the LLM, makes the decisions.

### Docker Desktop and containers
A **container** is a sealed box holding a program plus everything it needs to run. The `pgvector/pgvector:pg17` box, for example, contains a ready Linux + PostgreSQL + pgvector. **Docker** runs these boxes. Benefits: nothing to install by hand, identical behaviour on any machine, easy to delete. **Docker Compose** starts several containers together from one file; we use it for daily development. We capped Docker at 10 GB of RAM because Windows and your other apps already use a lot.

### Kubernetes and kind
**Kubernetes** runs containers the way companies do in production: it restarts crashed programs, runs scheduled jobs, stops one heavy job from starving the others, and updates the app without downtime. Real Kubernetes spans many machines; **kind** ("Kubernetes in Docker") fakes a small cluster inside Docker on your laptop. We use it to *demonstrate* those behaviours honestly, not to claim production scale.

### Terraform
**Terraform** describes infrastructure in text files ("I want a cluster with these namespaces and memory limits"), then creates it and later tells you if reality drifted from the files. It is "infrastructure as code": reproducible and reviewable like any other code.

### Git and GitHub
Every change is a commit; every phase ended with a pull request (PR) you approved. GitHub Actions (CI) will run the tests automatically on each PR.

**Check yourself**
- Why do we keep vectors in PostgreSQL instead of a separate vector database?
- What is the difference between Docker Compose and Kubernetes in this project, and why keep both?
- Why does the model run directly on Windows (Ollama) instead of inside a container?

---

## 5. What we did in each phase, and why

| Phase | What happened | Why it mattered |
| --- | --- | --- |
| 0 Requirements | Agreed the 9 features, what is out of scope, zero cost, and to start with one ingredient (creatine) end to end | A clear target stops the project from sprawling |
| 1 Data feasibility | Pulled real samples from DSLD and PMC and measured them | Design based on real data, not assumptions |
| 2 Architecture | Designed how the parts fit: one Python codebase, one database, rules-based verdicts, hybrid search | Decisions made once, written down, explainable |
| 3 Environment check | Inspected your laptop: 6 GB GPU, 32 GB RAM with little free, Windows only | The design must fit the machine it runs on |
| 4 Setup | Installed Terraform, kind, Python 3.13; set Ollama limits; pulled the models; verified everything works together | A working base before writing app code |

Each important decision is an **ADR** (Architecture Decision Record) in `docs/decisions/`: a one-page note saying the problem, the options, what we chose and why. You do not need to memorise numbers like "ADR-017"; what matters is being able to explain the choice.

The decisions worth being able to explain in an interview:

1. **Start with one ingredient, end to end.** Something works early, and every later improvement is measured against it.
2. **One codebase, one database.** One developer, one data model: microservices and extra databases would add work without benefit.
3. **The LLM extracts and explains; code decides.** Verdicts are reproducible and every one can be traced to a rule.
4. **Hybrid search in PostgreSQL with a multilingual embedding model.** One library serves four languages; keyword search covers exact terms.
5. **Ollama on Windows, not in the cluster.** Direct GPU access on a laptop card; the cluster treats it as an outside service.

**Check yourself**
- Pick one of the five decisions and explain it to an imaginary interviewer in three sentences.

---

## 6. Where the code lives

The project has three homes, each with one job:

| Home | Job | Can it run code? |
| --- | --- | --- |
| **GitHub** (`mohamed-mnasri/Supplement-Science`) | The master copy: every version, every pull request | No (it runs automatic checks, see CI below) |
| **Your PC folder** (`C:\Users\Mohamed\Desktop\PROJECTS\portfolio\Supplement_Science`) | Where the code actually runs, with your GPU, Docker and Ollama | Yes |
| **The project's shared folder** (`/mnt/project-files/Supplement_Science`) | A read-only copy, refreshed after each milestone, so you can read the docs anywhere | No |

Changes always go PC folder → pull request → GitHub. Nobody edits the shared copy directly.

---

## 7. Progress so far

Updated at the end of every milestone. Each milestone has its own lesson in this folder.

| Milestone | What it gave us, in plain words | Lesson |
| --- | --- | --- |
| Phases 0-5 | Goals, real-data check, design, laptop setup, the build plan | This guide |
| M0 Skeleton | An empty but working project: Python package with a `supsci` command, a database container on port 55432 with pgvector switched on, the first migration, a dbt connection, tests, and automatic checks on GitHub | [01-m0-skeleton.md](01-m0-skeleton.md) |
| M1 Model benchmark | Three local AI models tested on 30 real creatine claims. qwen3.5:4b invents the fewest facts; the laptop GPU hits 80 °C in minutes at full speed, so long jobs run half on the CPU. Then a clearer prompt plus a small clean-up step raised the score from 0.79 to 0.89, measured one change at a time | [02-m1-models.md](02-m1-models.md) |
| M2 Creatine data (in progress) | Part 1: a polite client for the NIH label database (waits between requests, retries with growing pauses), a `raw` table that stores each label exactly as sent with a fingerprint (content hash), and job tables so a crashed run resumes where it stopped. Running the import twice adds nothing the second time. Part 2: dbt turns the raw JSON into clean tables (labels, ingredients with amounts in mg, statements), checked by 24 tests and a 100-line hand check with 0 errors. Part 3: labels grouped into 285 products using NIH's same-product links, with possible formula changes detected between versions (each waits for a person to confirm it). Part 4: 869 open-licence creatine papers downloaded with full text; rules plus the local model kept 354 that are really about taking creatine | [03-m2-data.md](03-m2-data.md) |

### How to see M0 working on your laptop

Open PowerShell in the project folder and run, one line at a time:

```powershell
docker compose up -d
uv run supsci doctor
uv run pytest
```

`doctor` should print the PostgreSQL and pgvector versions; `pytest` should say all tests passed.

---

## 8. Glossary

Every new term from every milestone lands here, in plain words. Grouped by topic; look up anything you forget.

### AI and RAG

| Term | Plain meaning |
| --- | --- |
| LLM | A program trained on lots of text that writes text by predicting the next word |
| Parameters (e.g. "4B") | The numbers inside a model that were learned in training; 4B = 4 billion. More usually means smarter but bigger and slower |
| Quantisation (e.g. "4-bit") | Storing those numbers with less precision so the model fits in less memory, at a small cost in quality |
| Hallucination | A confident-sounding answer the model made up |
| RAG | Retrieval-Augmented Generation: search trusted documents first, then let the model answer from them with citations |
| Corpus | The collection of documents we search |
| Chunk | A paragraph-sized piece of a document |
| Embedding / vector | A list of numbers (1,024 for BGE-M3) representing a text's meaning |
| Cosine similarity | A score of how close two embeddings point; 1 = same meaning, 0 = unrelated |
| Full-text search | Keyword search |
| Hybrid search | Keyword + vector search, results merged |
| Prompt | The instructions and text sent to the LLM |
| Grounded | Every statement in an answer comes from the retrieved sources |
| Token | A piece of a word; models read and write text as tokens |
| JSON / JSON schema | A simple text format for structured data / a rulebook saying which fields exist and their types |
| Constrained decoding | Forcing the model to only produce output that fits the schema |
| Structured claim | A claim turned into fields: ingredient, form, dose, duration, population, comparator, and a list of effects (outcome, specific measure, direction) |
| Gold answer | The correct answer written by a person, used to score the model |
| True / false positive, false negative | Right value found / value invented / value missed |
| Precision, recall, F1 | Of what it filled in, how much was right / of what it should find, how much it found / one number balancing both |
| Dev set | The examples we look at and tune on. Scores on it look better than reality |
| Frozen set | Examples nobody looks at while tuning, scored once at the end: the honest score |
| Leakage | When test answers sneak into what the model sees (for example a test claim pasted into the prompt), making the score meaningless |
| Ablation | Measuring each change on its own (switching pieces off one at a time) to see what each one really contributes |
| Post-processor | Plain code that cleans the model's answer after it is written, for jobs rules do reliably |
| Run-to-run variation | The same model and prompt giving slightly different answers on different runs, even at temperature 0 |
| Latency, P95 | Time per request / the time 95% of requests stay under |
| Tokens per second | How fast a model writes |
| Benchmark | A fixed test run on several options to compare them |

### Data and databases

| Term | Plain meaning |
| --- | --- |
| Database / table / row | Organised storage: tables of rows, like spreadsheets that programs query |
| SQL | The language for asking a database questions |
| PostgreSQL | Our database |
| pgvector | Add-on that lets PostgreSQL store embeddings and find the closest ones |
| Schema | A folder inside the database grouping related tables (`raw`, `app`, `eval`, `staging`, `core`) |
| Connected component | A group of items joined by links, directly or through other items. We use it to group label versions into products |
| Recursive query | A SQL query that repeats itself on its own results until nothing new appears, for example following links step by step |
| JATS XML | The format PubMed Central uses for full-text papers: every part (title, abstract, sections, tables) is marked |
| XPath | A way to point at one part of an XML document, like a file path |
| Screening | Deciding which found papers are really evidence for our question, before using them |
| Raw layer | Data stored exactly as the source sent it, never edited, so cleaning can be redone without downloading again |
| Idempotent | Running it twice gives the same result as running it once: the second run adds nothing |
| Content hash | A fingerprint of a record (SHA-256). Same content, same fingerprint; one changed character, a different one |
| Throttling | Waiting between requests so we don't flood someone else's server |
| Backoff and jitter | After a failure, wait longer before each retry (1 s, 2 s, 4 s...), plus a small random extra so retries don't all arrive together |
| Work item / lease | One unit of a job's to-do list in the database / a time limit on a worker's claim, so a crashed worker's items come back |
| SKIP LOCKED | A SQL option meaning: lock one free row for me and skip rows someone else has locked, so two workers never take the same item |
| Migration | A numbered script that changes the database structure one step at a time; can move forward (upgrade) and back (downgrade) |
| Alembic | The tool that runs our migrations for the tables the app writes to |
| dbt | The tool that turns raw downloads into clean tables using SQL, and tests the data |
| API | A way for programs to ask another program for data over the web |
| Licence (CC BY, CC0) | The rules for reusing a document; CC BY = reuse with credit, CC0 = no conditions |

### Code and tools

| Term | Plain meaning |
| --- | --- |
| Dependency | A library written by others that our code uses |
| Virtual environment (`.venv`) | A private folder of libraries for one project |
| `pyproject.toml` | The project's ID card and shopping list of libraries |
| Lock file (`uv.lock`) | The receipt: exact versions installed, so every machine matches |
| uv | Installs Python and the libraries, creates `.venv`, writes the lock file |
| Package (`supsci`) | Our own code, organised in folders so it can be installed and imported |
| CLI | Command-line interface: a program you run by typing, like `uv run supsci doctor` |
| Ruff | Checks code style and common mistakes |
| Pyright | Checks types (text vs number, etc.) before the code runs |
| pytest / test | Runs small functions that check our code gives the right answer |
| `.env` / `.env.example` | Secret settings file (never on GitHub) and its harmless public template |

### Running things

| Term | Plain meaning |
| --- | --- |
| Container | A sealed box with a program and everything it needs |
| Image | The frozen template a container is started from (a recipe) |
| Volume | Storage outside the container so data survives deleting it (a fridge) |
| Port | A numbered door a program listens on; ours: Windows 55432 → container 5432 |
| Docker / Docker Compose | Runs containers / starts several from one file (`compose.yaml`) |
| Healthcheck | A command Docker runs regularly to see if the program inside is ready |
| Kubernetes | Runs containers like in production: restarts, schedules, limits resources |
| kind | A small Kubernetes cluster running inside Docker on the laptop |
| Terraform | Describes infrastructure in text files, creates it, and spots drift |
| Ollama | Runs AI models locally at `localhost:11434` |

### Working with GitHub

| Term | Plain meaning |
| --- | --- |
| Commit | A saved snapshot of changes with a message |
| Branch | A separate line of work, merged back when done |
| Pull request (PR) | A proposal to merge a branch, reviewed before merging |
| CI | GitHub runs the checks automatically on every PR (red cross = something failed) |
| ADR | A one-page note recording a decision: problem, options, choice, why |

---

## 9. What happens next

Each milestone starts with a short lesson **before** any code, and in each one you write or explain a meaningful piece yourself. Routine boilerplate I build and mention; the parts that carry real decisions, we do together. Your queued parts are listed in [../learning-log.md](../learning-log.md).

When you have time, send rough answers to any check-yourself question. That tells me what to explain more.