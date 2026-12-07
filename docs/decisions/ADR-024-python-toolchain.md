# ADR-024: Python toolchain

- **Status:** Approved 2026-12-07 by Mohamed (project chat: "proceed with next step")
- **Depends on:** ADR-020 (Python 3.13 via uv); closes the deferred "type checker, dependency manager" decision

## Problem

Milestone M0 needs a dependency manager, linter, formatter, type checker and test runner. All must be free, run on Windows and in CI, and be explainable by Mohamed.

## Options considered

- Dependency manager: **uv** (already installed, lock file, manages Python 3.13) vs Poetry vs pip + requirements files.
- Lint and format: **Ruff** (one tool for both) vs Flake8 + Black + isort.
- Type checker: **Pyright** (fast, strict mode per module, editor support in VS Code) vs mypy (older, wider plugin ecosystem, e.g. for SQLAlchemy).
- Tests: **pytest** with `pytest-cov`.

## Decision

**uv, Ruff, Pyright, pytest**, if approved. Pyright runs in `standard` mode for the whole package and `strict` for `domain/`, where the deterministic logic lives. Exact versions are pinned in `pyproject.toml` and `uv.lock` at M0.

## Trade-offs

uv and Ruff replace several tools each and are much faster, but are younger projects. Pyright is stricter and faster than mypy but has fewer plugins; SQLAlchemy 2.x typing works without a plugin. Pyright is written in TypeScript; the `pyright` package on PyPI fetches its own Node.js runtime, so no separate Node install is needed. All four are MIT or Apache-2.0.

## How it will be evaluated

CI time for lint + type check + unit tests at M0 and M5; number of type errors caught in `domain/` before tests.

## How to explain it in an interview

"I picked tools that each replace several older ones, kept strict typing where correctness matters most, and pinned everything in one lock file so CI and my laptop resolve the same versions."
