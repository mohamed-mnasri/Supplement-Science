# Scope

Approved 2026-12-11 (ADR-026). Replaces the verdict-engine scope, kept in
[archive/scope-verdict-engine.md](archive/scope-verdict-engine.md).

**Supplement Science** is a supplement research and intelligence platform: it integrates
supplement label data and open-access scientific literature through hybrid RAG, semantic search,
structured product comparison and source-grounded research assistance.

## Features

1. Product explorer (DSLD labels; manufacturer statements shown as printed; missing data shown
   as not stated).
2. Product comparison (deterministic; per serving separate from per day; no inferred daily dose;
   no scores or recommendations).
3. Research explorer (all covered supplements; browse, natural-language hybrid search, filters).
4. Ask the papers (retrieval restricted to selected papers; one model call; verified quotes;
   "could not be established" when the papers don't say; declines efficacy, advice and
   reconciliation questions; per-paper attribution, no consensus).
5. Research comparison (two to four papers side by side; unavailable where not recorded; no
   quality judgement).
6. Label history (deterministic differences between linked label versions; limitations stated).

## Out of scope

Verdicts on claims, stance classification, evidence weighting, consensus or contradiction
resolution, applicability or dose-adequacy judgements, effectiveness or quality scores,
multilingual queries or translation, medical or dosing advice, product rankings, live prices.

## Coverage

Eight supplements (creatine, protein, caffeine, BCAAs, beta-alanine, pre-workout blends,
citrulline, EAAs); 2,534 label versions of 1,434 products; 1,031 screened papers with full text
chunked and embedded (31,031 passages).

## Limitations

- Labels are the products NIH holds for the search terms used, not the whole market. NIH capture
  dates are not formulation dates; version order is inferred; history differences are detected
  automatically and not confirmed by hand.
- Author names are not stored (the ingest kept the citation string, not the author list); the
  app links to the original article instead.
- The paper assistant answers from at most eight passages; information elsewhere in a long paper
  can be missed, and then it says the answer could not be established. Tables and figures are not
  read.
- Study type is assigned automatically by the local model during screening and is unreliable:
  of 985 relevant papers whose abstract matches the rule-based "trial" pattern, the model
  labelled 924 as reviews. The app marks it "(auto)" and the filter should be used with that in
  mind.
- Answers take roughly 10–60 seconds on the development laptop (4B model).
- When a paraphrase cannot be fully traced to the quotes, the assistant shows the quotes
  instead (extractive answer); this is deliberate.
