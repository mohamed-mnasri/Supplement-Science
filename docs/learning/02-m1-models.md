# Lesson M1: choosing the AI model by measuring

Read before the M1 code. About 20 minutes. New words are in **bold** and in the glossary of [00-where-we-are.md](00-where-we-are.md).

## What M1 does, in one sentence

We give the same 30 supplement claims to three local AI models, score how well each one turns a claim into structured fields, time them, watch the GPU temperature, and pick a model from the numbers.

## 1. What an LLM actually does

An LLM reads text as **tokens** (pieces of words: "creatine" might be 2-3 tokens) and predicts the next token, again and again, until it decides to stop. Everything it "knows" is stored in its **parameters**: billions of numbers learned during training.

- **4B** means about 4 billion parameters. Bigger models usually reason and follow instructions better, but need more memory and run slower.
- **4-bit quantisation** stores each parameter in 4 bits instead of 16. The model shrinks to about a quarter of the size (qwen3.5:4b is about 3 GB) and loses a little quality. Without it, a 4B model would not fit in your 6 GB graphics card next to everything else.

Our candidates:

| Model | Size on disk | Why it is a candidate |
| --- | --- | --- |
| `qwen3.5:4b` | 3.3 GB | Strong multilingual model at this size; Apache-2.0 licence |
| `phi4-mini` | about 2.5 GB | Small model known for reasoning; MIT licence |
| `qwen3.5:2b` | 2.7 GB | A smaller baseline: is the 4B worth its extra cost? |

## 2. Why we need structured output (JSON)

Our app does not want a chatty answer. It wants fields it can compare with code:

```
Claim: "Take 5 g of creatine monohydrate daily for 8 weeks to boost bench press strength."

{
  "ingredient": "creatine",
  "form": "creatine monohydrate",
  "dose_amount": 5,
  "dose_unit": "g",
  "duration_weeks": 8,
  "population": null,
  "effects": [
    {"outcome": "strength", "measure": "bench press strength", "direction": "increase"}
  ],
  "comparator": null
}
```

That format is **JSON**: names in quotes, values that are text, numbers, `true`/`false` or `null` ("unknown"). A **JSON schema** is a rulebook that says which fields exist and what type each one is. Ollama can force the model to answer in a shape that matches the schema (**constrained decoding**: the model may only pick tokens that keep the answer valid).

Notice `population: null`. The claim does not say who, so the honest answer is "unknown". A model that fills in "athletes" because it sounds right is inventing a fact. Our scoring punishes that.

## 3. How we score the models

For each claim we wrote the correct answer by hand (the **gold** answer). Then for every field we compare the model's value with the gold value:

| Model says | Gold says | Counts as |
| --- | --- | --- |
| same value | same value | correct (**true positive**) |
| a value | `null` | invented (**false positive**) |
| `null` | a value | missed (**false negative**) |
| different value | a value | wrong (counts as both a false positive and a false negative) |
| `null` | `null` | correct, nothing to find |

From those counts:

- **Precision** = of the values the model filled in, how many were right? (High precision = it rarely invents.)
- **Recall** = of the values it should have found, how many did it find? (High recall = it rarely misses.)
- **F1** = one number balancing the two: `2 × precision × recall / (precision + recall)`.

Worked example on one claim with 3 known fields: the model gets 2 right, misses 1 and invents 1 extra. Precision = 2 / (2 + 1) = 0.67. Recall = 2 / (2 + 1) = 0.67. F1 = 0.67.

We also measure:

- **JSON validity**: share of answers that parse and match the schema.
- **Speed**: **tokens per second** and **latency** (seconds per claim). **P95 latency** = 95% of claims finish faster than this; it shows the slow cases an average hides.
- **Peak GPU temperature** during the run, against our 80 °C pause rule.

## 4. Why only 30 claims, and why they do not count as "the" evaluation

30 claims is small, so a difference of one or two claims between models is noise. M1 only needs to answer "is one model clearly better for our job on this machine?". The real, frozen evaluation set comes in M4 and is never used for choosing models or tuning prompts, so its scores stay honest.

The claims are drafted by Claude from real label statements and marked **synthetic** until you check them. Your check is what turns them into **human-reviewed** data.

## 5. Embeddings check (BGE-M3)

You already know an embedding is a list of 1,024 numbers for a text. Ollama serves BGE-M3, but Ollama converts models into its own format, which can change the numbers slightly. We want to know the vectors are essentially the same as the original model's.

**Cosine similarity**, by hand with 3 numbers instead of 1,024:

```
a = [1, 2, 3]      b = [1, 2, 4]
dot product   a·b = 1×1 + 2×2 + 3×4 = 17
length |a| = √(1+4+9)  = 3.742
length |b| = √(1+4+16) = 4.583
cosine = 17 / (3.742 × 4.583) = 0.991
```

0.991 means the two arrows point almost the same way. (You saw this exact pair in the Phase 4 check: pgvector reported a cosine *distance* of 0.0085, which is 1 − similarity.) If Ollama's BGE-M3 vectors have cosine similarity above about 0.99 with the original's for the same texts, we can use Ollama.

**Result (after your OK to download):** for all 236 test texts, in English, Arabic, French and Japanese, the similarity was 0.9999 or higher. The two versions also agreed on 99.3% of each text's 10 closest neighbours, which is what search actually uses. In plain words: Ollama's BGE-M3 is the same model, so we serve embeddings with Ollama and need nothing extra.

## What we found (in plain words)

1. **The first try failed, and that taught something.** The models scored badly at first (F1 around 0.65). They were writing "other" for "INCREASE MUSCLE STRENGTH". The reason: the instructions never told them what "strength" or "absorption" meant; that list only existed in the schema. After listing every allowed value with examples, scores rose to about 0.85-0.89. Lesson: a model only knows what you tell it.
2. **qwen3.5:4b invents the fewest facts.** Its precision was 0.90: about 9 in 10 values it filled in were right. phi4-mini found slightly more (higher recall) but also invented more (precision 0.79). For an evidence app, inventing is worse than leaving a field "unknown", so qwen3.5:4b is the recommendation.
3. **Your laptop gets hot fast.** At full GPU, every model reached about 80 °C within 3-4 minutes, which is our pause limit. With half of the model moved to the CPU (`num_gpu` 18), the GPU stayed at 69 °C and the answers were just as good, but each claim took about 14 seconds instead of 5. So: full GPU for one-off questions, half GPU for long batch jobs.
4. **Your review changed the design.** You spotted that item 6 states its dose as "2 tablets", that item 10 needs the specific tests (bench press, vertical jump, 100 yard dash), and that "no side effects" and "no bloating" had nowhere to go. One claim can say "more strength" and "no bloating" at the same time, so a single "direction" for the whole claim was wrong. The format now has a list of **effects**, each with its own outcome, specific measure and direction, and doses can be in tablets, capsules or scoops. With this harder format qwen3.5:4b and phi4-mini are close (F1 0.82 vs 0.83), but qwen3.5:4b still invents slightly less and is much better at the specific measures, so it stays the recommendation.
5. **The answer key is now fully yours.** You checked all 30 answers. Your second round found that "daily" had nowhere to go, so the format got a **frequency** field (format version claim-v2). On the reviewed answers, with prompt v4 and the clean-up code, qwen3.5:4b scores **F1 0.895**. This is still the dev set we tuned on, so the honest number comes later from the frozen set (M4).

Full numbers: [docs/evaluation.md](../evaluation.md) section 7. The decision written up: [ADR-025](../decisions/ADR-025-main-llm.md).

## Improving the extractor without fooling ourselves

When the new format made the score drop (F1 0.89 → 0.82), the obvious move was to "fix the prompt until the number goes up". That is easy to do and easy to get wrong. Three ideas keep us honest:

- **Dev set vs frozen set.** The 30 claims we tune on are the **dev set**: we look at its mistakes on purpose. A score on data you tuned against always looks better than it really is, the same way a student who has seen the exam scores higher. The real score will come from the **frozen set** (plan M4): claims nobody looks at while tuning, scored once at the end.
- **No leakage.** The new examples in the prompt are *invented* claims that look like the hard cases (scoops, "2,500mg", cyclists), never copies of the 30 test claims. If a test claim is pasted into the prompt as an example, the model just copies the answer and the score means nothing. That copying is called **leakage**.
- **Ablation: change one thing at a time.** We made two changes: (1) a clearer prompt with more examples (v3) and (2) a small piece of code that cleans the answer afterwards (the **post-processor**). If we only measure both together, we don't know which one helped, or whether one helped and the other hurt. So we measure three runs: old prompt with no clean-up (the baseline), old prompt with clean-up, new prompt with clean-up. Removing pieces one by one to see what each contributes is called an **ablation**.

**Why a post-processor?** The model kept writing "creatine hcl" as the ingredient and leaving `form` empty. A rule like "if the name contains a known base substance, split it" is 15 lines of code, never gets tired, and is easy to test (`tests/unit/test_postprocess.py`). The general rule: **let the model do what only a model can do (read messy language) and let code do what code can do reliably (lists, units, clean-up)**. See `src/supsci/llm/postprocess.py`.

**What I did not do:** change the answer key to make scores go up. Two gold answers (items 20 and 24) look debatable to me, but changing labels in the middle of tuning is another way of fooling ourselves, so they are listed for your review instead.

**What the measurements showed** (each setup run 3 times, qwen3.5:4b):

| Setup | F1 |
| --- | --- |
| Old prompt, no clean-up (baseline) | 0.79 |
| Old prompt + clean-up code | 0.83 |
| New prompt + clean-up code (now the default) | 0.89 |

So both changes helped, and we know by how much: the clean-up code fixed ingredients and forms (+0.04), and the new prompt mostly fixed directions, doses and units (+0.06). We are back at the level of the simpler format, on a harder task.

**A surprise worth remembering: the same run can give a different answer.** Temperature 0 is supposed to make the model repeat itself, but the very first baseline run scored 0.817 and the two repeats 0.793. One claim (item 10) came out differently. Graphics cards do arithmetic in slightly different orders from run to run, and a tiny difference can flip one word. That is why each setup was run three times: with 30 claims, a difference of 0.02 between two single runs can be pure luck.

**What is still weak:** the specific measures (F1 0.59). Looking at the mistakes, about half are not really the model's fault: the answer key itself is inconsistent ("reps during lifting" in one place, a measure that just repeats the category like "athletic performance" in another). Before tuning more, we need a clear rule for what counts as a measure. That rule is your call (see "Your part" below).

## Warm-up questions

1. Why does 4-bit quantisation matter on your laptop specifically?
2. A model fills `population: "athletes"` for a claim that never mentions a population. Which counts goes up: false positive or false negative? Why do we care?
3. Model A has precision 0.95 and recall 0.60; model B has 0.75 and 0.80. Which would you prefer for an evidence app, and why?
4. Compute the cosine similarity of `[1, 0]` and `[0, 1]`. What does the answer mean?

## Your part in M1 (queued)

1. ~~Check the 30 claims~~ Done 2026-12-08 (two rounds; led to claim-v1 and claim-v2).
2. **Explain** the scoring function in `src/supsci/llm/bench.py` (`score_fields`) in your own words, and decide one edge case with me: should `"5 g"` vs `"5000 mg"` count as the same dose?
3. **Review the Arabic and English explanations** each model wrote, and say which reads best.
4. ~~Decide a rule for "measure"~~ Applied from my recommendation (more specific than the outcome, shortest phrase); say if you disagree. Original question: Look at items 4, 5, 20, 24 and 30 in `eval/bench/m1_claims.jsonl`. Should a measure that only restates the category ("athletic performance" under performance) be null? Should it be the shortest phrase ("reps") or the full one ("reps during lifting")? Your rule goes into the labelling guide and the answer key.
5. **Explain** what `src/supsci/llm/postprocess.py` does to `{"ingredients": ["creatine hcl"], "form": null}`, and why this is done in code rather than in the prompt.
