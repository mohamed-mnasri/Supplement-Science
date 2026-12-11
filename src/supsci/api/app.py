"""Web app and JSON API: products, product comparison, label history, research search, paper
comparison and the source-grounded paper assistant.

FastAPI serves server-rendered Jinja2 pages; HTMX swaps the assistant's answer into the page
without a JavaScript build (ADR-016). Selections travel in the URL (`?ids=...`), so pages are
shareable and the server keeps no session state.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Annotated, Any

from fastapi import FastAPI, Form, HTTPException, Query, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from sqlalchemy import Connection, create_engine, text
from sqlalchemy.exc import SQLAlchemyError

from supsci import explore, rag
from supsci.config import get_settings

app = FastAPI(title="Supplement Science")
templates = Jinja2Templates(directory=Path(__file__).parent / "templates")
app.mount("/static", StaticFiles(directory=Path(__file__).parent / "static"), name="static")
_engine = None

SUPPLEMENTS = list(explore.SUPPLEMENTS)


@contextmanager
def db() -> Iterator[Connection]:
    global _engine
    if _engine is None:
        _engine = create_engine(get_settings().database_url, pool_pre_ping=True)
    with _engine.connect() as conn:
        yield conn


def page(request: Request, name: str, **ctx: Any) -> HTMLResponse:
    return templates.TemplateResponse(request, name, {"supplements": SUPPLEMENTS, **ctx})


def _ids(values: list[str]) -> list[str]:
    out: list[str] = []
    for v in values:
        out += [x.strip() for x in v.split(",") if x.strip()]
    return list(dict.fromkeys(out))


# ------------------------------------------------------------------------------------ pages


@app.get("/", response_class=HTMLResponse)
def home(request: Request) -> HTMLResponse:
    with db() as conn:
        cov = explore.coverage(conn)
    return page(request, "home.html", coverage=cov)


@app.get("/products", response_class=HTMLResponse)
def products(request: Request, q: str = "", supplement: str = "") -> HTMLResponse:
    with db() as conn:
        rows = explore.search_products(conn, q, supplement, limit=40)
    return page(request, "products.html", rows=rows, q=q, supplement=supplement)


@app.get("/products/compare", response_class=HTMLResponse)
def products_compare(request: Request, ids: Annotated[list[str], Query()] = []) -> HTMLResponse:  # noqa: B006
    dsld = [int(i) for i in _ids(ids) if i.isdigit()][:4]
    with db() as conn:
        table = explore.compare_products(conn, dsld)
    return page(request, "products_compare.html", t=table)


@app.get("/products/{dsld_id}", response_class=HTMLResponse)
def product_page(request: Request, dsld_id: int) -> HTMLResponse:
    with db() as conn:
        p = explore.product(conn, dsld_id)
    if p is None:
        raise HTTPException(404, "label not found")
    return page(request, "product.html", p=p)


@app.get("/research", response_class=HTMLResponse)
def research(
    request: Request,
    q: str = "",
    supplement: str = "",
    study_type: str = "",
    year_from: str = "",
    page_no: Annotated[int, Query(alias="page", ge=1)] = 1,
) -> HTMLResponse:
    year = int(year_from) if year_from.isdigit() else None
    with db() as conn:
        rows, notice = explore.search_papers(conn, q, supplement, study_type, year, page_no)
    return page(
        request,
        "research.html",
        rows=rows,
        q=q,
        supplement=supplement,
        study_type=study_type,
        year_from=year_from,
        study_types=explore.STUDY_TYPES,
        page_no=page_no,
        notice=notice,
        has_next=len(rows) == explore.PAGE_SIZE,
    )


@app.get("/research/compare", response_class=HTMLResponse)
def research_compare(request: Request, ids: Annotated[list[str], Query()] = []) -> HTMLResponse:  # noqa: B006
    with db() as conn:
        papers = explore.compare_papers(conn, _ids(ids)[:4])
    return page(request, "research_compare.html", papers=papers)


@app.get("/research/{pmcid}", response_class=HTMLResponse)
def paper_page(request: Request, pmcid: str) -> HTMLResponse:
    with db() as conn:
        p = explore.paper(conn, pmcid)
    if p is None:
        raise HTTPException(404, "paper not found")
    return page(request, "paper.html", p=p)


@app.get("/ask", response_class=HTMLResponse)
def ask_page(request: Request, ids: Annotated[list[str], Query()] = []) -> HTMLResponse:  # noqa: B006
    with db() as conn:
        papers = explore.compare_papers(conn, _ids(ids)[:4])
    return page(request, "ask.html", papers=papers)


@app.post("/ask", response_class=HTMLResponse)
def ask_answer(
    request: Request,
    question: Annotated[str, Form()],
    ids: Annotated[str, Form()],
) -> HTMLResponse:
    with db() as conn:
        a = rag.ask(conn, question.strip(), _ids([ids])[:4])
    return page(request, "answer.html", a=a, question=question)


# -------------------------------------------------------------------------------- JSON API


class AskBody(BaseModel):
    question: str
    pmcids: list[str]


@app.get("/api/products")
def api_products(q: str = "", supplement: str = "") -> list[dict[str, Any]]:
    with db() as conn:
        return explore.search_products(conn, q, supplement)


@app.get("/api/products/{dsld_id}")
def api_product(dsld_id: int) -> dict[str, Any]:
    with db() as conn:
        p = explore.product(conn, dsld_id)
    if p is None:
        raise HTTPException(404, "label not found")
    return p


@app.get("/api/papers")
def api_papers(q: str = "", supplement: str = "") -> list[dict[str, Any]]:
    with db() as conn:
        rows, _notice = explore.search_papers(conn, q, supplement)
    return [r.paper | {"excerpts": r.excerpts} for r in rows]


@app.get("/api/papers/{pmcid}")
def api_paper(pmcid: str) -> dict[str, Any]:
    with db() as conn:
        p = explore.paper(conn, pmcid)
    if p is None:
        raise HTTPException(404, "paper not found")
    return p


@app.post("/api/ask")
def api_ask(body: AskBody) -> dict[str, Any]:
    with db() as conn:
        return rag.to_dict(rag.ask(conn, body.question, body.pmcids[:4]))


@app.get("/healthz")
def healthz() -> dict[str, str]:
    """Liveness: the process answers."""
    return {"status": "ok"}


@app.get("/readyz")
def readyz() -> dict[str, str]:
    """Readiness: the database answers. The model server is optional (the app degrades)."""
    try:
        with db() as conn:
            conn.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise HTTPException(503, "database unavailable") from exc
    return {"status": "ready"}
