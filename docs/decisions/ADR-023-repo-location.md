# ADR-023: Where the code lives: GitHub, the PC folder and the shared folder

- **Status:** Accepted 2026-12-07
- **Depends on:** Supersedes the clone location in ADR-020; the rest of ADR-020 stands

## Problem

ADR-020 placed the repository at `D:\projects\supplement-science`. During Phase 4 the project moved to the portfolio folder, and a read-only copy for reading away from the laptop was wanted too. That copy lives in a file library that can store and show files but cannot run Python, Docker or Ollama and does not track versions.

## Options considered

- A: Three homes with one master copy: GitHub is the source of truth; the portfolio folder on the laptop is the working copy where code runs; the shared folder holds a read-only copy refreshed at the end of each milestone.
- B: Work only in the shared folder (cloud). Nothing could run on the laptop's GPU, Docker or Ollama.
- C: Move the PC clone to D: as ADR-020 says.

## Decision

**A.** Changes are made in the PC folder, committed and pushed to GitHub through pull requests; after each merge the shared folder copy is refreshed. Nobody edits the shared copy directly. Docker images, volumes and Ollama models stay at their default locations; `OLLAMA_MODELS` can move models to D: later if C: runs short.

## Trade-offs

One master (GitHub) means no confusion about which copy is current. The shared copy can lag behind GitHub between refreshes, so it is for reading, not editing. C: has about 168 GB free, enough for a repository under 100 MB.

## How it will be evaluated

The shared copy matches `main` after each milestone merge; free space on C: checked at M2 (data) and M9 (cluster images).

## How to explain it in an interview

"GitHub was the single source of truth, my laptop was where everything ran, and a read-only copy lived in the project's shared space so I could read the docs anywhere."
