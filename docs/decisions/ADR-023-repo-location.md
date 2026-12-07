# ADR-023: Repository location on C:

- **Status:** Proposed 2026-12-07 (Phase 5)
- **Depends on:** Supersedes the clone location in ADR-020; the rest of ADR-020 stands

## Problem

ADR-020 placed the repository at `D:\projects\supplement-science`. During Phase 4 Mohamed asked for the project to live in his portfolio folder, and it was cloned to `C:\Users\Mohamed\Desktop\PROJECTS\portfolio\Supplement_Science`.

## Options considered

- A: Keep the clone in the portfolio folder on C:.
- B: Move it to D: as ADR-020 says.

## Decision

**A**, if approved. The repository stays at `C:\Users\Mohamed\Desktop\PROJECTS\portfolio\Supplement_Science`. Docker images, volumes and Ollama models stay at their default locations; `OLLAMA_MODELS` can move models to D: later if C: runs short.

## Trade-offs

C: has about 168 GB free, enough for a repository under 100 MB; keeping all portfolio projects in one folder matches how Mohamed works. D: had more space, which matters for data and models, not for the repository.

## How it will be evaluated

Free space on C: checked at M2 (data) and M9 (cluster images).

## How to explain it in an interview

"The code lives with my other portfolio projects; the heavy data lives in Docker volumes, so the repo location barely matters."
