# Development tooling register

Claude Code configuration used to *develop* Supplement Science. None of it is required to build, test or run the application.

Approved 2026-12-07 (tooling review). Scope for everything below: project (committed under `.claude/`), except the output-style selection, which is per developer in `.claude/settings.local.json` (git-ignored).

## Active

| Item | Type | Source | Version / commit | Licence | Local edits | Added in | Remove by |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Permission rules | settings | written for this project | — | — | — | Repo setup | Delete entries from `.claude/settings.json` |
| `supplement-mentor` | output style | written for this project, based on Claude Code's built-in Learning style | — | — | — | Repo setup | `/output-style default`, delete `.claude/output-styles/supplement-mentor.md` |

## Planned (approved; each re-reviewed at its pinned commit and proposed with a diff when its phase starts)

| # | Item | Source | Reviewed commit | Licence | Planned edits | Phase |
| --- | --- | --- | --- | --- | --- | --- |
| 5 | `verification-before-completion`, `systematic-debugging` | [obra/superpowers](https://github.com/obra/superpowers) | 22f0b46 (v7.0.2) | MIT | Remove references to other Superpowers skills and the plugin bootstrap | Phase 4 |
| 6 | `pyright-lsp` plugin (optional) | [anthropics/claude-plugins-official](https://github.com/anthropics/claude-plugins-official) | 99f40fd | Apache-2.0 | None; project scope | Phase 4, if Pyright is chosen |
| 7 | `writing-plans`, `test-driven-development` | obra/superpowers | 22f0b46 | MIT | Plans go to `docs/plan.md`; no auto-commits; no worktree step | Phase 5 |
| 8 | `pgvector-semantic-search`, `design-postgres-tables` | [timescale/pg-aiguide](https://github.com/timescale/pg-aiguide) | 1aef6e4 | Apache-2.0 | Drop pgvectorscale/Timescale pushes; note BGE-M3 is 1024-d | DB / retrieval milestone |
| 9 | `using-dbt-for-analytics-engineering`, `adding-dbt-unit-test`, `running-dbt-commands`, `maintaining-dbt-documentation` | [dbt-labs/dbt-agent-skills](https://github.com/dbt-labs/dbt-agent-skills) | b8facde | Apache-2.0 | Remove dbt MCP, Fusion and Cloud instructions | dbt milestone, only if dbt is approved |
| 10 | `terraform-style-guide`, `terraform-test` | [hashicorp/agent-skills](https://github.com/hashicorp/agent-skills) | 5e30fa5 | MPL-2.0 | None expected; keep licence file beside each | Terraform milestone |
| 12 | `regex-vs-llm-structured-text`, `content-hash-cache-pattern` | [affaan-m/ecc](https://github.com/affaan-m/ecc) | 4adeee6 (v2.2.3) | MIT | Remove ECC agent references | Feature 1 / Feature 9 milestones |
| 13 | Reviewer subagents: Architecture, Data Auditor, RAG Evaluator, Infrastructure | written for this project (ECC agents as templates) | — | — | Read-only tools; no "use proactively" | When each first review is due |
| 14 | Custom skills: project-context-sync, data-readiness-audit, milestone-verification, rag-evaluation, technical-mentor | written for this project | — | — | — | After each workflow has run once by hand |

## Rejected (2026-12-07)

ECC full plugin and installers; Superpowers plugin and SessionStart hook; Anthropic learning/explanatory output-style plugins (built into Claude Code); Context7; hosted pg-aiguide MCP; ICM Architect install and restructure mode; `security-guidance` plugin; ECC `search-first`, `cost-aware-llm-pipeline`, `mle-workflow`, `api-design`, `deployment-patterns`, `e2e-testing`, `security-scan`. A development-time `scientific-evidence-review` skill is deliberately not created, to keep evaluation labels human-reviewed.

Full reasoning: [Tooling Recommendation Report](https://claude.ai/artifact/6QjosSs6taUMhaF28E9SBy).
