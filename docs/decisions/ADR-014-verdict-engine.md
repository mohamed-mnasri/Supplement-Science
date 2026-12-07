# ADR-014: Deterministic verdict rules; the LLM extracts, classifies and explains

- **Status:** Proposed 2026-12-07 (Phase 2; awaiting Mohamed's approval)
- **Depends on:** ADR-001, ADR-010

## Problem

Verdicts on real products must be consistent, explainable and conservative; LLMs are inconsistent with numbers and confident when wrong.

## Options considered

- A: LLM reads evidence and writes the verdict.
- B: LLM extracts claims and study facts and labels passage stance; Python computes applicability, evidence level and the verdict from a versioned decision table; the LLM writes the explanation from the rule trace.

## Decision (recommended)

**B.**

## Trade-offs

Rules need careful design and review, and can be too rigid for unusual claims; that is handled by abstaining (Unable to assess) rather than guessing.

## How it will be evaluated

Unsupported-verdict rate, abstention accuracy and verdict agreement with human labels against baseline A on the frozen set.

## How to explain it in an interview

"The model is good at reading and bad at deciding consistently, so I gave it the reading jobs and kept the decision in code I can test and replay. Every verdict stores the rule trace that produced it."
