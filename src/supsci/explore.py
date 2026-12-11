"""Read-only queries behind the web app: products, comparison, label history and research.

Everything here is deterministic SQL over the dbt core tables (labels) and the screened,
chunked research corpus. Nothing here judges a product or a study: values are shown as the
label or the paper states them, and a value that is not stated is returned as None.
"""

from dataclasses import dataclass, field
from typing import Any

import httpx
from markupsafe import Markup
from sqlalchemy import Connection, text

from supsci.retrieval.search import search

DSLD_LABEL_URL = "https://dsld.od.nih.gov/label/{}"
PMC_URL = "https://pmc.ncbi.nlm.nih.gov/articles/{}/"

# Supplements with a screened research corpus (supsci.ingredients); labels are filtered by the
# normalised ingredient name dbt assigns (seed ingredient_synonyms).
SUPPLEMENTS = {
    "creatine": ["creatine"],
    "caffeine": ["caffeine"],
    "beta-alanine": ["beta-alanine"],
    "citrulline": ["citrulline"],
    "bcaa": ["leucine", "isoleucine", "valine"],
    "eaa": ["lysine", "threonine", "methionine", "phenylalanine"],
    "protein": [
        "protein",
        "whey protein",
        "casein protein",
        "soy protein",
        "rice protein",
        "pea protein",
        "milk protein",
    ],
    "pre-workout": ["caffeine", "beta-alanine", "citrulline"],
}

# ------------------------------------------------------------------------------- products

PRODUCTS = text(
    """
    SELECT lv.dsld_id, lv.brand_name, lv.full_name, lv.entry_date, lv.product_id,
           lv.serving_quantity, lv.serving_unit_raw,
           (SELECT array_agg(DISTINCT li.ingredient ORDER BY li.ingredient)
              FROM core.label_ingredient li
             WHERE li.label_version_id = lv.label_version_id AND li.ingredient IS NOT NULL)
             AS ingredients
    FROM core.label_version lv
    WHERE lv.is_current
      AND (:q = '' OR lv.full_name ILIKE :like OR lv.brand_name ILIKE :like)
      AND (CAST(:ings AS text[]) IS NULL OR EXISTS (
            SELECT 1 FROM core.label_ingredient li
             WHERE li.label_version_id = lv.label_version_id
               AND li.ingredient = ANY(CAST(:ings AS text[]))))
    ORDER BY lv.entry_date DESC NULLS LAST, lv.dsld_id
    LIMIT :limit
    """
)

LABEL = text(
    """
    SELECT lv.*, p.label_count, p.link_basis
    FROM core.label_version lv
    LEFT JOIN core.product p ON p.product_id = lv.product_id
    WHERE lv.dsld_id = :id AND lv.is_current
    """
)

INGREDIENTS = text(
    """
    SELECT li.ingredient_name, li.ingredient, li.form, li.amount_raw, li.unit_raw, li.amount_mg,
           li.unit_kind, li.in_blend, li.blend_name, li.amount_disclosed, li.nested_order,
           li.operator
    FROM core.label_ingredient li
    JOIN core.label_version lv ON lv.label_version_id = li.label_version_id AND lv.is_current
    WHERE li.dsld_id = :id
    ORDER BY li.row_order, li.nested_order NULLS FIRST
    """
)

STATEMENTS = text(
    """
    SELECT s.statement_type, s.statement_text
    FROM core.label_statement s
    JOIN core.label_version lv ON lv.label_version_id = s.label_version_id AND lv.is_current
    WHERE s.dsld_id = :id
    ORDER BY s.statement_order
    """
)

VERSIONS = text(
    """
    SELECT dsld_id, full_name, brand_name, entry_date, inferred_sequence, off_market
    FROM core.label_version
    WHERE product_id = :pid AND is_current
    ORDER BY inferred_sequence
    """
)

CHANGES = text(
    """
    SELECT fc.change_type, fc.subject, fc.old_value, fc.new_value, fc.status,
           fc.from_dsld_id, fc.to_dsld_id, a.entry_date AS from_date, b.entry_date AS to_date
    FROM core.formulation_change fc
    LEFT JOIN core.label_version a ON a.dsld_id = fc.from_dsld_id AND a.is_current
    LEFT JOIN core.label_version b ON b.dsld_id = fc.to_dsld_id AND b.is_current
    WHERE fc.product_id = :pid
    ORDER BY b.entry_date NULLS LAST, fc.to_dsld_id, fc.change_type, fc.subject
    """
)


def search_products(
    conn: Connection, q: str = "", supplement: str = "", limit: int = 30
) -> list[dict[str, Any]]:
    ings = SUPPLEMENTS.get(supplement)
    rows = conn.execute(
        PRODUCTS,
        {"q": q.strip(), "like": f"%{q.strip()}%", "ings": ings, "limit": limit},
    ).mappings()
    return [dict(r) for r in rows]


def product(conn: Connection, dsld_id: int) -> dict[str, Any] | None:
    label = conn.execute(LABEL, {"id": dsld_id}).mappings().first()
    if label is None:
        return None
    pid = label["product_id"]
    versions = [dict(r) for r in conn.execute(VERSIONS, {"pid": pid}).mappings()] if pid else []
    changes = [dict(r) for r in conn.execute(CHANGES, {"pid": pid}).mappings()] if pid else []
    return {
        "label": dict(label),
        "ingredients": [dict(r) for r in conn.execute(INGREDIENTS, {"id": dsld_id}).mappings()],
        "statements": [dict(r) for r in conn.execute(STATEMENTS, {"id": dsld_id}).mappings()],
        "versions": versions,
        "changes": changes,
        "source_url": DSLD_LABEL_URL.format(dsld_id),
    }


# ----------------------------------------------------------------------------- comparison


def _ingredient_key(row: dict[str, Any]) -> str:
    """Formulation-aware: creatine monohydrate and creatine HCl are separate rows."""
    name = (row["ingredient"] or row["ingredient_name"] or "").strip().lower()
    form = (row["form"] or "").strip().lower()
    return f"{name} ({form})" if form and form != name else name


def _declared(row: dict[str, Any]) -> str | None:
    """The amount as printed, with its operator ("< 1 g")."""
    if row["amount_raw"] is None or row.get("amount_disclosed") is False:
        return None
    op = row.get("operator") or "="
    text_ = f"{row['amount_raw']:g} {row['unit_raw'] or ''}".strip()
    return text_ if op == "=" else f"{op} {text_}"


def _per_day(amount_mg: float | None, max_daily: float | None) -> float | None:
    """Only when the label states the maximum servings a day; never guessed."""
    if amount_mg is None or max_daily is None:
        return None
    return float(amount_mg) * float(max_daily)


def compare_products(conn: Connection, dsld_ids: list[int]) -> dict[str, Any]:
    """Side-by-side table: one row per ingredient and form, one column per product.

    Each cell lists the label's own rows unchanged: nothing is summed, so two forms of an
    ingredient never merge. Amounts are per serving as printed (operator kept). A maximum
    per-day amount is shown only when the label states its maximum daily servings and the
    amount is an exact, disclosed mass."""
    products = [p for p in (product(conn, i) for i in dsld_ids) if p is not None]
    keys: list[str] = []
    cells: dict[str, dict[int, list[dict[str, Any]]]] = {}
    for p in products:
        did = p["label"]["dsld_id"]
        max_daily = p["label"]["max_daily_servings"]
        for r in p["ingredients"]:
            if r["nested_order"] is not None:
                continue  # parts of a blend are shown under the blend on the product page
            k = _ingredient_key(r)
            if not k:
                continue
            if k not in cells:
                keys.append(k)
                cells[k] = {}
            exact = (r.get("operator") or "=") == "=" and r["amount_disclosed"] is not False
            cells[k].setdefault(did, []).append(
                {
                    "name": r["ingredient_name"],
                    "form": r["form"],
                    "declared": _declared(r),
                    "mg": r["amount_mg"],
                    "max_per_day_mg": _per_day(r["amount_mg"], max_daily) if exact else None,
                    "in_blend": r["in_blend"],
                    "disclosed": r["amount_disclosed"],
                }
            )
    shared = [k for k in keys if len(cells[k]) == len(products)]
    order = shared + [k for k in keys if k not in shared]
    return {"products": products, "rows": [(k, cells[k]) for k in order], "shared": set(shared)}


# ------------------------------------------------------------------------------- research

PAPERS = text(
    """
    SELECT a.pmcid, a.title, a.pub_year, a.journal, a.doi, a.article_type,
           array_agg(DISTINCT s.ingredient ORDER BY s.ingredient) AS supplements,
           (SELECT array_agg(DISTINCT t) FROM app.article_screening s2, unnest(s2.evidence_tags) t
             WHERE s2.pmcid = a.pmcid AND s2.content_hash = a.content_hash) AS tags,
           max(s.llm_study_type) AS study_type
    FROM core.article a
    JOIN app.article_screening s ON s.pmcid = a.pmcid AND s.content_hash = a.content_hash
     AND s.relevant AND s.screener_version = 'screen-v2'
    WHERE (CAST(:ing AS text) IS NULL OR s.ingredient = :ing)
      AND (CAST(:pmcids AS text[]) IS NULL OR a.pmcid = ANY(CAST(:pmcids AS text[])))
      AND (CAST(:year_from AS int) IS NULL OR a.pub_year >= :year_from)
      AND NOT coalesce(a.is_retracted, false)
    GROUP BY a.pmcid, a.title, a.pub_year, a.journal, a.doi, a.article_type, a.content_hash
    HAVING CAST(:study_type AS text) IS NULL OR max(s.llm_study_type) = :study_type
    ORDER BY a.pub_year DESC NULLS LAST, a.pmcid
    LIMIT :limit OFFSET :offset
    """
)

PAPER = text(
    """
    SELECT a.pmcid, a.pmid, a.doi, a.title, a.abstract, a.article_type, a.pub_year, a.journal,
           a.keywords, a.license_code, a.citation, a.is_retracted, a.content_hash
    FROM core.article a WHERE a.pmcid = :pmcid
    """
)

SECTIONS = text(
    """
    SELECT c.chunk_id, c.kind, c.section_path, c.text
    FROM app.chunk c JOIN core.article a ON a.pmcid = c.pmcid AND a.content_hash = c.content_hash
    WHERE c.pmcid = :pmcid
    ORDER BY c.chunk_index
    """
)

STUDY_TYPES = {
    "human_trial": "Human trial",
    "human_observational": "Observational study",
    "review": "Review",
    "animal": "Animal study",
    "in_vitro": "Lab (in vitro) study",
    "other": "Other",
}


@dataclass
class PaperResult:
    paper: dict[str, Any]
    excerpts: list[dict[str, Any]] = field(default_factory=lambda: list[dict[str, Any]]())


def clean_title(title: str | None) -> str:
    """Titles come from JATS and may hold markup (<i>, <sup>): keep the text only. The page
    escapes it, so nothing from a paper is rendered as HTML."""
    return Markup(title or "").striptags()


def _with_type(p: dict[str, Any]) -> dict[str, Any]:
    p["title"] = clean_title(p.get("title"))
    p["study_type_label"] = STUDY_TYPES.get(p.get("study_type") or "", "Not stated")
    p["url"] = PMC_URL.format(p["pmcid"])
    return p


def _params(**kw: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "ing": None, "pmcids": None, "year_from": None, "study_type": None,
        "limit": 400, "offset": 0,
    }  # fmt: skip
    return base | kw


PAGE_SIZE = 25


def search_papers(
    conn: Connection,
    q: str = "",
    supplement: str = "",
    study_type: str = "",
    year_from: int | None = None,
    page: int = 1,
    limit: int = PAGE_SIZE,
) -> tuple[list[PaperResult], str]:
    """Returns (papers, notice). Without a query: papers newest first, filtered in SQL and
    paginated. With a query: hybrid search (keyword + BGE-M3, RRF) over passages, grouped by
    paper, then the same filters; if the embedding model is unreachable, keyword search only.
    Filters run in SQL before the page limit."""
    ing = supplement or None
    st = study_type or None
    offset = max(0, page - 1) * limit
    notice = ""
    if not q.strip():
        rows = conn.execute(
            PAPERS,
            _params(ing=ing, year_from=year_from, study_type=st, limit=limit, offset=offset),
        ).mappings()
        return [PaperResult(_with_type(dict(r))) for r in rows], notice
    # Ask for more passages when filters will drop some, so a page still fills up.
    k = 200 if (st or year_from) else 80
    try:
        hits = search(conn, q.strip(), k=k, ingredient=ing)
    except httpx.HTTPError:
        hits = search(conn, q.strip(), k=k, ingredient=ing, mode="fulltext")
        notice = "Semantic search is unavailable (Ollama not reachable): keyword results only."
    order = list(dict.fromkeys(h.pmcid for h in hits))
    meta = {
        r["pmcid"]: dict(r)
        for r in conn.execute(
            PAPERS, _params(pmcids=order, year_from=year_from, study_type=st)
        ).mappings()
    }
    out: list[PaperResult] = []
    for pmcid in order:
        if pmcid not in meta:
            continue
        excerpts = [{"section": h.section_path, "text": h.text} for h in hits if h.pmcid == pmcid][
            :2
        ]
        out.append(PaperResult(_with_type(meta[pmcid]), excerpts))
    return out[offset : offset + limit], notice


def paper(conn: Connection, pmcid: str) -> dict[str, Any] | None:
    row = conn.execute(PAPER, {"pmcid": pmcid}).mappings().first()
    if row is None:
        return None
    meta = conn.execute(PAPERS, _params(pmcids=[pmcid], limit=1)).mappings().first()
    p = dict(row) | (
        {"supplements": meta["supplements"], "tags": meta["tags"], "study_type": meta["study_type"]}
        if meta
        else {"supplements": [], "tags": [], "study_type": None}
    )
    p = _with_type(p)
    p["sections"] = [dict(r) for r in conn.execute(SECTIONS, {"pmcid": pmcid}).mappings()]
    p["doi_url"] = f"https://doi.org/{p['doi']}" if p.get("doi") else None
    return p


def compare_papers(conn: Connection, pmcids: list[str]) -> list[dict[str, Any]]:
    return [p for p in (paper(conn, i) for i in pmcids) if p is not None]


def coverage(conn: Connection) -> list[dict[str, Any]]:
    return [
        dict(r)
        for r in conn.execute(
            text(
                """
                SELECT s.ingredient, count(*) FILTER (WHERE s.relevant) AS papers
                FROM app.article_screening s WHERE s.screener_version = 'screen-v2'
                GROUP BY s.ingredient ORDER BY papers DESC
                """
            )
        ).mappings()
    ]
