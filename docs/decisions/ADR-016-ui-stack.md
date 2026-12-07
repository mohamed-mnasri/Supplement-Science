# ADR-016: Server-rendered UI with FastAPI templates and HTMX

- **Status:** Proposed 2026-12-07 (Phase 2; awaiting Mohamed's approval)
- **Depends on:** ADR-011

## Problem

The demo, multilingual answers and Arabic right-to-left layout need a real UI; one developer whose strength is Python.

## Options considered

- A: Streamlit.
- B: React or Next.js single-page app.
- C: FastAPI with Jinja2 templates and HTMX for partial updates.

## Decision (recommended)

**C.**

## Trade-offs

Less interactive polish than a React app; in return no JavaScript build chain, and RTL is plain HTML/CSS (dir attribute, logical properties). Streamlit was rejected for weak RTL control and a prototype look.

## How it will be evaluated

Arabic RTL rendering review by Mohamed; UI latency as part of API P95.

## How to explain it in an interview

"The product is about evidence, not front-end complexity, so I kept the UI server-rendered in the same Python service, which made right-to-left Arabic and four languages straightforward."
