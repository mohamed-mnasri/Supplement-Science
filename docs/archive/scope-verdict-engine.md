> **Superseded (2026-12-11).** This document describes the earlier verdict engine, removed from the app in the simplification recorded in [ADR-026](../decisions/ADR-026-research-platform.md). It is kept for history; the code is in git history before that change.

# Scope

Approved 2026-12-07 (Phase 0). Changes need an ADR.

**Supplement Science: Multilingual Sports Nutrition Intelligence Platform.** It examines sports nutrition marketing claims, compares declared formulations with published research, retrieves supporting and contradicting evidence, and explains transparent, evidence-grounded verdicts. It separates what manufacturers claim, what labels declare, what research supports, whether that research applies to the actual formulation, and what remains uncertain.

It is an evidence intelligence platform, not a recommendation engine. No diagnosis, personal prescriptions, safety certification or unsupported health claims.

## Functional scope

| # | Feature | Approved shape |
| --- | --- | --- |
| 1 | Marketing Claim Compiler | Turns claims into schema-validated, PICO-style structured claims; unknown fields stay unknown. Claim sources per ADR-001. Evaluated on human-labelled examples. |
| 2 | Ingredient vs Evidence Gap | Compares declared ingredient identity, form, amount, units and serving with study conditions, including proprietary blends. Deterministic maths. Matching a study dose is not proof of efficacy. |
| 3 | Evidence Review | Contradiction-aware retrieval: supporting, contradicting, inconclusive, indirect evidence and reviews. Techniques kept only if evaluation justifies them. No manufactured disagreement; no paper counting as consensus. |
| 4 | Supplement Comparison | Ingredients, forms, amounts, transparency, applicability, claim assessments, gaps, user-entered prices and unit costs. No live pricing. Cheaper is not better. |
| 5 | Multilingual RAG | English, Arabic, French, Japanese queries over a mainly English corpus; answers in the chosen language with original citations; one shared index. Validation per ADR-009. |
| 6 | Research Quality Assessment | Observable study characteristics (design, size, population, comparator, duration, outcomes, limitations, funding, conflicts, date, retraction). No automated GRADE/Cochrane, no credibility percentages. |
| 7 | Evidence-Level Distinction | Ingredient, formulation, exact-product, indirect, insufficient. The level shapes the verdict. |
| 8 | Explainable Verdicts | Supported, conditional, mixed, contradicted, insufficient, unable to assess. Fully traceable. "Not retrieved" is distinct from "refuted". Abstains when unsure. |
| 9 | Historical Formulation Tracking | Core scope (ADR-010). Built on NIH "same product" label links; version order and capture dates labelled inferred; each reported change confirmed by hand. Never claims when a manufacturer changed a formula. |

Initial ingredient shortlist for Phase 1 testing (ADR-005): creatine, caffeine, beta-alanine, citrulline, BCAAs, EAAs, whey and plant protein, pre-workout blends. Delivery starts with a creatine vertical slice (ADR-004).

## Excluded

B2B dashboard; camera, OCR or barcode input; personalised prescriptions; diagnosis; health profiles; live price scraping; paid APIs; unnecessary multi-agent designs; fine-tuning without demonstrated need. Fat burners, testosterone boosters, steroids, hormones and general supplements are out of the initial category scope.

## Non-functional requirements

- **Must demonstrate meaningfully:** Kubernetes, Terraform, PostgreSQL, pgvector, embeddings, vector search, advanced RAG, incremental ingestion, data modelling, data quality validation, automated evaluation, source citations, access control, privacy protection, CI/CD, observability, failure handling and recovery.
- **Zero cost and licensing:** free and open-source tools only, no paid APIs. Research full text only from CC BY and CC0 articles (ADR-003).
- **Business-ready engineering:** idempotent incremental ingestion, retries, failed-record handling, lineage, dataset and document versioning, structured logging, token and compute accounting (in place of money cost tracking), resource monitoring, reproducible deployments.
- **Access control:** a limited but real scenario, such as public research vs private workspace documents.
- **Evaluation:** baselines first; a frozen evaluation set kept apart from development data; synthetic, human-reviewed and independently validated examples labelled as such. Provisional targets (85% Recall@10, 85% extraction F1, 95% citation correctness) are to be set properly after Phase 1 baselines.
- **Honesty:** a local cluster is not production high availability; no invented metrics.
