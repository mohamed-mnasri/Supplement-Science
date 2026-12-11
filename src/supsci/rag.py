"""Source-grounded questions about selected research papers.

One model call per question:

1. hybrid search (keyword + BGE-M3, RRF) restricted to the selected papers, plus each paper's
   bibliographic record, so "when was it published" can be answered from metadata;
2. the model answers in JSON with the source ids and exact quotes it relied on;
3. code checks every quote word for word against its source and every number in the answer
   against the verified quotes. An answer without a verified quote, or with a number no quote
   contains, is withheld and reported as "could not be established".

The assistant reports what papers say, attributed to the paper. It does not judge whether a
supplement works, rank studies or settle disagreements between them.
"""

import json
import os
import re
from dataclasses import dataclass, field
from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import Connection, text

from supsci.domain.checks import quote_found, unsupported_numbers
from supsci.llm.ollama import chat
from supsci.retrieval.search import search

RAG_VERSION = "rag-v1"
MODEL = os.environ.get("SUPSCI_RAG_MODEL", "qwen3.5:4b")
PASSAGES_PER_PAPER = 4
MAX_PASSAGES = 8
NOT_FOUND = "This could not be established from the selected papers."
OUT_OF_SCOPE = (
    "I can report what the selected papers say (methods, participants, doses, outcomes, the "
    "authors' own conclusions), but I don't judge whether a supplement works, give advice or "
    "decide between conflicting studies."
)

SYSTEM = """Answer a question about research papers from the numbered sources only.
First copy the exact sentences from the sources that contain the answer, each with its source
id (copy character for character, no ellipses). Then write a one or two sentence answer based
only on those sentences, attributing findings to the paper ("The authors reported ...").
Never use outside knowledge.
status: "answered" if the copied sentences contain the answer; "not_found" if no source
states it."""

# Questions the assistant does not take on: efficacy in general, advice, rankings and
# settling disagreements. Checked in code before any model call.
OUT_OF_SCOPE_RE = re.compile(
    r"^\s*(does|do|is|are|can|will|would|should)\b.*\b(work|works|effective|worth|safe for me|"
    r"recommend|best|better than)\b"
    r"|\bshould i\b|\brecommend\b|\bwhich (supplement|product|brand|study|paper) is (better|best"
    r"|right|correct)\b|\bwho is right\b|\b(the|a) best\b",
    re.I,
)


class Citation(BaseModel):
    source: str = Field(description="Source id such as S2.")
    quote: str = Field(description="Exact words copied from that source.")


class ModelAnswer(BaseModel):
    # Quotes first: a small model answers better after copying the evidence (extract, then
    # answer), and a quote-less answer is easy to reject.
    citations: list[Citation]
    answer: str
    status: Literal["answered", "not_found"]


@dataclass
class Answer:
    status: str  # answered, not_found, out_of_scope
    answer: str
    citations: list[dict[str, Any]] = field(default_factory=lambda: list[dict[str, Any]]())
    rejected: list[dict[str, Any]] = field(default_factory=lambda: list[dict[str, Any]]())
    sources: list[dict[str, Any]] = field(default_factory=lambda: list[dict[str, Any]]())
    note: str = ""
    model: str = MODEL


META = text(
    """
    SELECT pmcid, title, journal, pub_year, doi, article_type, citation
    FROM core.article WHERE pmcid = ANY(:ids)
    """
)


def _metadata_source(m: dict[str, Any]) -> str:
    parts = [f"Title: {m['title']}"]
    if m.get("journal"):
        parts.append(f"Journal: {m['journal']}")
    if m.get("pub_year"):
        parts.append(f"Publication year: {m['pub_year']}")
    if m.get("citation"):
        parts.append(f"Citation: {m['citation']}")
    if m.get("doi"):
        parts.append(f"DOI: {m['doi']}")
    return ". ".join(parts) + "."


def gather_sources(
    conn: Connection, question: str, pmcids: list[str], vector: list[float] | None = None
) -> list[dict[str, Any]]:
    """The numbered sources the model sees: a bibliographic record per paper, then the top
    passages from the selected papers only."""
    sources: list[dict[str, Any]] = []
    for m in conn.execute(META, {"ids": pmcids}).mappings():
        sources.append(
            {
                "pmcid": m["pmcid"],
                "title": m["title"],
                "section": "Bibliographic record",
                "chunk_id": None,
                "text": _metadata_source(dict(m)),
            }
        )
    k = min(MAX_PASSAGES, PASSAGES_PER_PAPER * max(1, len(pmcids)))
    for h in search(conn, question, k=k, pmcids=pmcids, vector=vector):
        sources.append(
            {
                "pmcid": h.pmcid,
                "title": h.title,
                "section": h.section_path or h.kind,
                "chunk_id": h.chunk_id,
                "text": h.text,
            }
        )
    for i, s in enumerate(sources, 1):
        s["id"] = f"S{i}"
    return sources


def _prompt(question: str, sources: list[dict[str, Any]]) -> str:
    blocks = [
        f"[{s['id']}] {s['pmcid']} | {s['title']} | {s['section']}\n{s['text']}" for s in sources
    ]
    return "Sources:\n\n" + "\n\n".join(blocks) + f"\n\nQuestion: {question}"


def check_answer(raw: ModelAnswer, sources: list[dict[str, Any]]) -> Answer:
    """Deterministic grounding: only verified quotes are shown, and every number in the answer
    must appear in a verified quote or in the passage that quote was taken from."""
    by_id = {s["id"]: s for s in sources}
    if raw.status == "not_found":
        return Answer("not_found", NOT_FOUND)
    good: list[dict[str, Any]] = []
    bad: list[dict[str, Any]] = []
    for c in raw.citations:
        s = by_id.get(c.source.strip("[] "))
        entry = {
            "source": c.source,
            "quote": c.quote,
            "pmcid": s["pmcid"] if s else None,
            "title": s["title"] if s else None,
            "section": s["section"] if s else None,
            "chunk_id": s["chunk_id"] if s else None,
        }
        # Bibliographic fields are short ("Journal: Pharmaceutics"), so two words suffice there.
        need = 2 if s and s["chunk_id"] is None else 3
        (good if s and quote_found(c.quote, s["text"], min_words=need) else bad).append(entry)
    if not good:
        return Answer("not_found", NOT_FOUND, rejected=bad, note="no verified quote")
    cited = {c["source"].strip("[] ") for c in good}
    missing = unsupported_numbers(raw.answer, [by_id[s]["text"] for s in cited])
    if missing:
        return Answer(
            "not_found",
            NOT_FOUND,
            rejected=bad + good,
            note=f"numbers not in the cited passages: {', '.join(sorted(missing))}",
        )
    return Answer("answered", raw.answer.strip(), citations=good, rejected=bad)


def ask(
    conn: Connection,
    question: str,
    pmcids: list[str],
    *,
    num_gpu: int | None = None,
    vector: list[float] | None = None,
) -> Answer:
    if not pmcids:
        return Answer("not_found", "Select at least one paper first.")
    if OUT_OF_SCOPE_RE.search(question):
        return Answer("out_of_scope", OUT_OF_SCOPE)
    sources = gather_sources(conn, question, pmcids, vector)
    res = chat(
        MODEL,
        SYSTEM,
        _prompt(question, sources),
        schema=ModelAnswer.model_json_schema(),
        num_gpu=num_gpu,
        num_ctx=8192,
    )
    try:
        raw = ModelAnswer.model_validate_json(res.content)
    except ValidationError:
        return Answer("not_found", NOT_FOUND, sources=sources, note="invalid model output")
    out = check_answer(raw, sources)
    out.sources = sources
    return out


def to_dict(a: Answer) -> dict[str, Any]:
    return json.loads(json.dumps(a.__dict__, default=str))
