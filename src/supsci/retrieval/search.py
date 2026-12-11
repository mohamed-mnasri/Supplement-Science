"""Hybrid search over app.chunk: keyword (full-text) + vector (BGE-M3), fused with RRF.

Both searches run with the same metadata filters (architecture 4.4): only articles kept by the
screener, never retracted ones, and optionally only human studies (no `animal` or `in_vitro`
rule tag). Vector search is exact (no approximate index) at this corpus size (ADR-017).
"""

from dataclasses import dataclass, field

from sqlalchemy import Connection, text

from supsci.llm.ollama import embed
from supsci.retrieval.chunking import CHUNKER_VERSION
from supsci.retrieval.fusion import rrf

EMBED_MODEL = "bge-m3"
CANDIDATES = 50  # taken from each list before fusing

_FILTERS = """
    c.chunker_version = :cv
    AND EXISTS (
        SELECT 1 FROM app.article_screening AS s
        WHERE s.pmcid = c.pmcid AND s.content_hash = c.content_hash AND s.relevant
          AND s.screener_version = :screener
          AND (CAST(:ingredient AS text) IS NULL OR s.ingredient = :ingredient)
          AND (NOT :human_only OR NOT (s.evidence_tags && ARRAY['animal', 'in_vitro']))
    )
    AND NOT coalesce(a.is_retracted, false)
    AND (CAST(:pmcids AS text[]) IS NULL OR c.pmcid = ANY(CAST(:pmcids AS text[])))
"""

_FROM = """
    FROM app.chunk AS c
    JOIN core.article AS a ON a.pmcid = c.pmcid AND a.content_hash = c.content_hash
"""

# Words joined with OR: a claim sentence rarely has every word in one passage. ts_rank_cd then
# rewards passages where more of the words appear close together.
FULLTEXT = text(
    f"""
    WITH q AS (
        SELECT replace(plainto_tsquery('english', :q)::text, '&', '|')::tsquery AS query
    )
    SELECT c.chunk_id
    {_FROM}
    CROSS JOIN q
    WHERE c.tsv @@ q.query AND {_FILTERS}
    ORDER BY ts_rank_cd(c.tsv, q.query, 1) DESC, c.chunk_id
    LIMIT :n
    """
)

DENSE = text(
    f"""
    SELECT c.chunk_id
    {_FROM}
    WHERE c.embedding IS NOT NULL AND {_FILTERS}
    ORDER BY c.embedding <=> CAST(:v AS vector), c.chunk_id
    LIMIT :n
    """
)

DETAILS = text(
    """
    SELECT c.chunk_id, c.pmcid, c.kind, c.section_path, c.text, a.title, a.pub_year,
           coalesce((SELECT array_agg(DISTINCT t) FROM app.article_screening AS s,
                     unnest(s.evidence_tags) AS t
                     WHERE s.pmcid = c.pmcid AND s.content_hash = c.content_hash
                       AND s.screener_version = :screener), '{}') AS evidence_tags
    FROM app.chunk AS c
    JOIN core.article AS a ON a.pmcid = c.pmcid AND a.content_hash = c.content_hash
    WHERE c.chunk_id = ANY(:ids)
    """
)


@dataclass(frozen=True)
class Hit:
    chunk_id: int
    pmcid: str
    kind: str
    section_path: str
    text: str
    title: str
    pub_year: int | None
    tags: list[str] = field(default_factory=lambda: list[str]())
    score: float = 0.0
    ranks: dict[str, int] = field(default_factory=lambda: dict[str, int]())


def _params(
    human_only: bool,
    screener: str,
    ingredient: str | None = None,
    pmcids: list[str] | None = None,
) -> dict[str, object]:
    return {
        "cv": CHUNKER_VERSION,
        "screener": screener,
        "human_only": human_only,
        "ingredient": ingredient,
        "pmcids": pmcids or None,
    }


def fulltext_ids(
    conn: Connection,
    query: str,
    n: int,
    human_only: bool = False,
    screener: str = "screen-v2",
    ingredient: str | None = None,
    pmcids: list[str] | None = None,
) -> list[int]:
    params = {"q": query, "n": n, **_params(human_only, screener, ingredient, pmcids)}
    return [r.chunk_id for r in conn.execute(FULLTEXT, params)]


def dense_ids(
    conn: Connection,
    vector: list[float],
    n: int,
    human_only: bool = False,
    screener: str = "screen-v2",
    ingredient: str | None = None,
    pmcids: list[str] | None = None,
) -> list[int]:
    v = "[" + ",".join(f"{x:.7g}" for x in vector) + "]"
    params = {"v": v, "n": n, **_params(human_only, screener, ingredient, pmcids)}
    return [r.chunk_id for r in conn.execute(DENSE, params)]


def search(
    conn: Connection,
    query: str,
    *,
    k: int = 10,
    mode: str = "hybrid",
    human_only: bool = False,
    screener: str = "screen-v2",
    vector: list[float] | None = None,
    ingredient: str | None = None,
    pmcids: list[str] | None = None,
) -> list[Hit]:
    """Top-k chunks for a query. mode: "hybrid", "fulltext" or "dense" (the two baselines).
    `pmcids` restricts the search to selected papers (the RAG assistant)."""
    lists: dict[str, list[int]] = {}
    if mode in ("hybrid", "fulltext"):
        lists["fulltext"] = fulltext_ids(
            conn, query, CANDIDATES, human_only, screener, ingredient, pmcids
        )
    if mode in ("hybrid", "dense"):
        if vector is None:
            vector = embed(EMBED_MODEL, [query])[0]
        lists["dense"] = dense_ids(
            conn, vector, CANDIDATES, human_only, screener, ingredient, pmcids
        )
    if not lists:
        raise ValueError(f"unknown mode {mode!r}")
    fused = rrf(list(lists.values()))[:k]
    ids = [chunk_id for chunk_id, _ in fused]
    rows = {r.chunk_id: r for r in conn.execute(DETAILS, {"ids": ids, "screener": screener})}
    hits: list[Hit] = []
    for chunk_id, score in fused:
        r = rows[chunk_id]
        ranks = {name: ids_.index(chunk_id) + 1 for name, ids_ in lists.items() if chunk_id in ids_}
        hits.append(
            Hit(
                r.chunk_id,
                r.pmcid,
                r.kind,
                r.section_path,
                r.text,
                r.title,
                r.pub_year,
                list(r.evidence_tags),
                score,
                ranks,
            )
        )
    return hits
