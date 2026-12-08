# ADR-017: Hybrid retrieval in PostgreSQL with a multilingual embedding model

- **Status:** Approved 2026-12-07 by Mohamed (PR #2)
- **Depends on:** ADR-003, ADR-009, Phase 3 hardware

## Problem

Queries arrive in four languages over a mostly English corpus; contradicting evidence must not be crowded out; the brief rules out a separate vector database without need.

## Options considered

- A: Separate vector database plus a search engine.
- B: pgvector dense only.
- C: PostgreSQL full-text plus pgvector dense, fused with reciprocal rank fusion, metadata filters, support and counter queries per claim; candidate embedding model BGE-M3 (MIT); exact search first, HNSW only if latency requires it.

## Decision

**C.** Embedding model and serving path confirmed in Phase 3.

**Serving path confirmed 2026-12-08 (M1):** BGE-M3 is served by Ollama (`bge-m3`). Against the reference BAAI/bge-m3 (sentence-transformers, CPU) on 236 texts (209 English DSLD statements, 9 each Arabic, French and Japanese), the vectors were the same: cosine min 0.9999, median 1.0, and 99.3% agreement on each text's 10 nearest neighbours. No separate embedding server is needed. Results: `eval/results/m1/embed_check.json`; script: `eval/bench/embed_check.py`.

## Trade-offs

One database keeps metadata filtering and joins simple and transactional; pgvector at this corpus size (tens of thousands of chunks) does not need a dedicated engine. Cross-lingual dense retrieval may lose precision on technical terms, which full-text over canonical English terms compensates for.

## How it will be evaluated

Recall@K, nDCG and contradicting-evidence recall per language against full-text-only and dense-only baselines; HNSW recall versus exact search and P50/P95 latency.

## How to explain it in an interview

"I measured hybrid against each half on a frozen set, per language. The relational filters, joins to study metadata and access control all live next to the vectors, which is why pgvector made more sense than another database."
