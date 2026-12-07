# ADR-025: Main LLM and thermal profile

- **Status:** Proposed 2026-12-07 (milestone M1)
- **Depends on:** ADR-022; M1 benchmark in `docs/evaluation.md` section 7

## Problem

ADR-022 left the exact 3-4B model to a benchmark. The model extracts structured claims, labels passages and writes explanations in four languages, on a 6 GB laptop GPU that reaches 80 °C within minutes at full load.

## Options considered

- A: `qwen3.5:4b` (Apache-2.0): field precision 0.896, F1 0.888, 4.7 s per claim.
- B: `phi4-mini` (MIT): higher recall (0.916) but lower precision (0.788): it invents more values; fastest at 3.8 s.
- C: `qwen3.5:2b` (Apache-2.0): F1 0.849, precision 0.820, most tokens per second.

## Decision

**A, `qwen3.5:4b`**, if approved, with two run profiles:

- **Interactive** (one request from the UI): full GPU.
- **Batch jobs** (extraction or labelling over many items): `num_gpu` limited to about half the layers (18 in M1), which kept the GPU at 69 °C instead of 81 °C, at about 3 times the latency.

`qwen3.5:2b` stays as the fallback if memory gets tight; phi4-mini can be removed (`ollama rm phi4-mini`).

## Trade-offs

Precision matters more than recall here: a missing field becomes "unknown", which the app handles honestly; an invented field becomes a false fact. The 4B model is the slowest of the three but the gap is under a second per claim. Results are provisional until Mohamed reviews the 30 gold answers; if his corrections change the ranking, this ADR is revisited before M3.

## How it will be evaluated

Re-run `uv run supsci bench` after the gold review; claim extraction on the M4 frozen set; Arabic and English explanation review.

## How to explain it in an interview

"I benchmarked three small local models on the same claims, picked the one that invented the fewest facts rather than the fastest, and ran batch jobs with half the layers on the CPU because the laptop GPU hit 80 °C in three minutes."
