"""Minimal web page (M3): paste a claim or pick a label statement, see the verdict and sources.

FastAPI serves server-rendered Jinja2 pages; HTMX swaps the result into the page without a
JavaScript build (ADR-016). The assessment itself is `supsci.assess.pipeline.assess`.
"""

from pathlib import Path
from typing import Annotated, Any

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import create_engine, text

from supsci.assess.pipeline import assess
from supsci.config import get_settings

app = FastAPI(title="Supplement Science")
templates = Jinja2Templates(directory=Path(__file__).parent / "templates")
engine = create_engine(get_settings().database_url, pool_pre_ping=True)

LABELS = text(
    """
    SELECT lv.dsld_id, lv.brand_name, lv.full_name, lv.entry_date
    FROM core.label_version lv
    WHERE lv.is_current AND (lv.full_name ILIKE :q OR lv.brand_name ILIKE :q)
      AND EXISTS (SELECT 1 FROM core.label_statement s
                  WHERE s.label_version_id = lv.label_version_id AND s.is_general_statement)
    ORDER BY lv.entry_date DESC NULLS LAST
    LIMIT 15
    """
)
STATEMENTS = text(
    """
    SELECT s.statement_text
    FROM core.label_statement s
    JOIN core.label_version lv ON lv.label_version_id = s.label_version_id AND lv.is_current
    WHERE s.dsld_id = :id AND s.is_general_statement
    ORDER BY s.statement_order
    LIMIT 40
    """
)

VERDICT_CLASS = {
    "Supported": "good",
    "Conditional support": "warn",
    "Mixed": "warn",
    "Contradicted": "bad",
    "Insufficient evidence": "muted",
    "Unable to assess": "muted",
}


@app.get("/", response_class=HTMLResponse)
def home(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(request, "index.html", {})


@app.get("/labels", response_class=HTMLResponse)
def labels(request: Request, q: str = "") -> HTMLResponse:
    rows: list[Any] = []
    if len(q.strip()) >= 2:
        with engine.connect() as conn:
            rows = list(conn.execute(LABELS, {"q": f"%{q.strip()}%"}).mappings())
    return templates.TemplateResponse(request, "labels.html", {"labels": rows})


@app.get("/labels/{dsld_id}", response_class=HTMLResponse)
def label_statements(request: Request, dsld_id: int) -> HTMLResponse:
    with engine.connect() as conn:
        rows = [r.statement_text for r in conn.execute(STATEMENTS, {"id": dsld_id})]
    return templates.TemplateResponse(
        request, "statements.html", {"dsld_id": dsld_id, "statements": rows}
    )


@app.post("/assess", response_class=HTMLResponse)
def assess_claim(
    request: Request,
    claim: Annotated[str, Form()],
    dsld_id: Annotated[str, Form()] = "",
) -> HTMLResponse:
    label_id = int(dsld_id) if dsld_id.strip().isdigit() else None
    with engine.connect() as conn:
        result = assess(conn, claim.strip(), dsld_id=label_id)
    return templates.TemplateResponse(
        request,
        "result.html",
        {"a": result, "css": VERDICT_CLASS.get(result.verdict, "muted")},
    )
