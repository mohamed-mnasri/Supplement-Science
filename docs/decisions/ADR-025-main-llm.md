# ADR-025: Main LLM and thermal profile

- **Status:** Proposed 2026-12-07 (milestone M1); updated the same day after Mohamed's answer-key review (schema claim-v1)
- **Depends on:** ADR-022; M1 benchmark in `docs/evaluation.md` section 7

## Problem

ADR-022 left the exact 3-4B model to a benchmark. The model extracts structured claims, labels passages and writes explanations in four languages, on a 6 GB laptop GPU that reaches 80 °C within minutes at full load.

## Options considered (schema claim-v1, prompt v2)

- A: `qwen3.5:4b` (Apache-2.0): field precision 0.843, recall 0.793, F1 0.817; measures F1 0.684; 5.3 s per claim.
- B: `phi4-mini` (MIT): precision 0.812, recall 0.839, F1 0.825; measures F1 0.550; 4.3 s; invented a form and a dose on reviewed item 27.
- C: `qwen3.5:2b` (Apache-2.0): F1 0.729; measures F1 0.304.

## Decision

**A, `qwen3.5:4b`**, if approved, with two run profiles:

- **Interactive** (one request from the UI): full GPU.
- **Batch jobs** (extraction or labelling over many items): `num_gpu` limited to about half the layers (18 in M1), which kept the GPU at 69 °C instead of 81 °C, at about 3 times the latency.

`phi4-mini` stays installed as the runner-up until the full answer key is reviewed; `qwen3.5:2b` can be removed.

## Trade-offs

A and B are now close overall. A is preferred because it invents slightly less (higher precision), captures specific measures much better, and the Qwen family is stronger in Arabic and Japanese, which Features 5 and 7 need. A missing field becomes "unknown", which the app handles honestly; an invented field becomes a false fact. With only 4 of 30 items reviewed, the ranking can still change: the benchmark is re-run after the rest of the review, before M3.

## How it will be evaluated

Re-run `uv run supsci bench` after the full gold review; claim extraction on the M4 frozen set; Arabic and English explanation review.

## How to explain it in an interview

"I benchmarked three small local models on the same claims. Reviewing the answer key showed my schema couldn't express 'more strength, no side effects', so I changed the schema and re-ran. I picked the model that invented the fewest facts, not the fastest, and ran batch jobs with half the layers on the CPU because the laptop GPU hit 80 °C in three minutes."
