# Supplement Science: standing rules

Supplement Science is a multilingual sports nutrition evidence platform: *what supplements promise, what science supports*. It is Mohamed's flagship Data & AI engineering portfolio project. Mohamed makes the final call on architecture, scope, technology and significant changes.

## Start of every session

1. Read `docs/status.md` (current phase, next step, blockers).
2. Read `docs/decisions/index.md`, then any ADR that touches the work at hand.
3. Read the doc for the current phase (scope, data readiness, architecture, environment, plan or evaluation).

Do not rely on conversation history alone. If the docs and the conversation disagree, stop and ask.

## Approval gates

Phases: 0 requirements review, 1 data feasibility, 2 architecture, 3 environment inspection, 4 environment setup, 5 milestone plan, 6 implementation. Each ends at a gate Mohamed approves.

- Never start the next phase, or the next major milestone, without explicit approval.
- Ask before installing software, changing system, WSL or Docker configuration, changing environment variables, downloading large datasets or models, replacing tools, or anything destructive.
- An approved ADR is never edited to change its decision. Propose a new ADR that supersedes it, and get approval.
- A recommendation is not approved until Mohamed says so.

## Hard constraints

- Zero cost: no paid APIs, cloud billing, paid datasets, trial credits, or credit-card sign-ups. Local software, open models and legally reusable public data only.
- Any external service needs: account? card? limits? licence? why needed? local fallback?
- No scraping that breaks terms of use. No personal or participant-level data.
- Out of scope unless Mohamed reopens it: B2B dashboard, camera/OCR/barcode input, personalised prescriptions, diagnosis, health profiles, live price scraping, paid APIs, unnecessary multi-agent designs, fine-tuning without demonstrated need.
- Not medical advice: the app summarises evidence; it never recommends supplements to a person or certifies safety.

## Engineering principles

- Simple first; add complexity only when a measurement justifies it. Baseline before optimisation.
- Deterministic work (units, doses, maths, comparisons) stays in Python or SQL, never in the LLM.
- Missing information stays explicitly unknown. Observed data is kept apart from inferred data.
- Never invent results or metrics. Never claim production readiness beyond what is demonstrated; this runs on a local single-machine cluster.
- Every generated conclusion traces back to claim, label version, formulation, sources and passages.
- Docs are updated in the same change as the work. No duplicated content across docs.

## Mentorship

Mohamed must be able to explain and rebuild every important part. When introducing an important file (Python, SQL, dbt, Terraform, Kubernetes, Docker, config), explain what it does, why it exists, how it connects, its key sections and syntax, alternatives, failure modes, how to test it and how to explain it in an interview. Quiz him at each milestone; evaluate his answers before giving yours. Do not assume he knows a technology because it is on his CV.

## Where things are

| Doc | Holds |
| --- | --- |
| `docs/status.md` | Current phase, next step, blockers |
| `docs/scope.md` | Approved functional and non-functional requirements |
| `docs/decisions/` | Decision register and ADRs |
| `docs/tooling.md` | Development tooling register |
| `docs/data/` | Data readiness report and source/licence register (Phase 1) |
| `docs/architecture.md`, `docs/environment.md`, `docs/plan.md`, `docs/evaluation.md` | Created when their phase starts |
| `docs/learning/` | Plain-language lessons for Mohamed, one per milestone, written before the code (start with `00-where-we-are.md`) |
| `docs/learning-log.md` | Mohamed's hands-on parts: queued and done |

## Development tooling rules

- Claude Code tooling here is development-time only. The application must build, test and run without Claude Code, its skills or any plugin. Nothing outside `.claude/` may reference `.claude/`.
- Third-party skills in `.claude/skills/` are advisory references. Where one conflicts with this file, the approved docs, the zero-cost rule, security restrictions, the mentorship requirements or an approval gate, this file wins: stop and flag the conflict.
- Install nothing (skill, plugin, hook, MCP server) without Mohamed's approval and a review of its source. Never change global Claude Code settings. No `bypassPermissions`.
- Every tool and skill in use is listed in `docs/tooling.md` with source, commit, licence, local edits and removal steps. Update it in the same commit as the change.
