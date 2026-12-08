# Status

Last updated: 2026-12-08

| Item | State |
| --- | --- |
| Current phase | Phase 6: implementation, milestone M2 creatine data (part 4: articles and screening) |
| Last gate passed | M2 part 3 merged 2026-12-08 (PR #11) |
| Next step | M2 part 5: JATS-aware chunking and BGE-M3 embeddings (enrich job); Mohamed decides chunk size |
| Next gate | M2 part 4 PR merged |
| Schedule | None; work proceeds at Mohamed's pace |
| Mohamed's queued parts | See `docs/learning-log.md` |

## Working agreements

- 2026-12-08: Mohamed pre-approved all PR merges ("do not ask for permission for each merge, yes for all from now on"). Claude merges green PRs without asking; destructive or outside-folder actions still need his OK, and Phase 5/6 gates are unchanged.

## Blockers

None.

## Open questions

- Still open from Phase 1 (non-blocking): ODS reuse terms; Retraction Watch dataset licence. DSLD rate limit: still undocumented, observed 2026-12-08 (429s when runs follow each other); the client now slows down on 429 and recovers.
- Free RAM was 5 GB at validation; Compose and the kind cluster run one at a time (plan section 3).