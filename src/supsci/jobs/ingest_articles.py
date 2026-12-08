"""ingest-articles: copy open-licence research articles into raw.pmc_article.

Same pattern as ingest-labels: a job run, one work item per PMCID, leases, upsert by
(pmcid, content_hash). Articles that are not CC BY / CC0, or are retracted, are skipped with an
outcome saying why; they are never stored (ADR-003).
"""

import json
from collections.abc import Callable
from typing import Any

from sqlalchemy import Connection, Engine, text

from supsci.ingredients import get as get_ingredient
from supsci.jobs import queue
from supsci.sources.dsld import content_hash
from supsci.sources.pmc import ALLOWED_LICENCES, SOURCE_VERSION, PmcClient

JOB_NAME = "ingest-articles"

UPSERT = text(
    """
    WITH existing AS (
        SELECT EXISTS (SELECT 1 FROM raw.pmc_article WHERE pmcid = :id) AS known
    ), up AS (
        INSERT INTO raw.pmc_article
            (pmcid, pmc_version, content_hash, source_version, metadata, jats_xml, job_run_id)
        VALUES (:id, :v, :h, :sv, CAST(:meta AS jsonb), :xml, :run)
        ON CONFLICT (pmcid, content_hash) DO UPDATE SET last_seen_at = now()
        RETURNING (xmax = 0) AS inserted
    )
    SELECT up.inserted, existing.known FROM up, existing
    """
)


def store_article(conn: Connection, run_id: int, meta: dict[str, Any], xml: str) -> str:
    row = conn.execute(
        UPSERT,
        {
            "id": meta["pmcid"],
            "v": int(meta.get("version") or 1),
            "h": content_hash({"metadata": meta, "xml": xml}),
            "sv": SOURCE_VERSION,
            "meta": json.dumps(meta, ensure_ascii=False),
            "xml": xml,
            "run": run_id,
        },
    ).one()
    inserted, known = bool(row[0]), bool(row[1])
    if not inserted:
        return "unchanged"
    return "new_version" if known else "inserted"


def process_article(conn_factory: Engine, client: PmcClient, run_id: int, pmcid: str) -> str:
    meta = client.metadata(pmcid)
    if meta is None:
        return "not_in_pmc_cloud"
    if meta.get("license_code") not in ALLOWED_LICENCES:
        return "skipped_licence"
    if meta.get("is_retracted"):
        return "skipped_retracted"
    xml = client.jats_xml(meta)
    with conn_factory.begin() as conn:
        return store_article(conn, run_id, meta, xml)


CANDIDATE = text(
    "INSERT INTO app.article_candidate (ingredient, pmcid, job_run_id) "
    "VALUES (:ing, :id, :run) ON CONFLICT DO NOTHING"
)


def run_ingest_articles(
    engine: Engine,
    query: str | None = None,
    limit: int = 1000,
    *,
    ingredient: str = "creatine",
    resume: bool = False,
    client: PmcClient | None = None,
    progress: Callable[[str], None] = lambda _msg: None,
) -> dict[str, Any]:
    pmc = client or PmcClient()
    if query is None:
        # creatine was first ingested with a broader search (no design filter); keep it
        query = get_ingredient(ingredient).pmc_query(trials_and_reviews=ingredient != "creatine")
    with engine.begin() as conn:
        run_id = queue.latest_unfinished_run(conn, JOB_NAME) if resume else None
        resumed = run_id is not None
        if run_id is None:
            run_id = queue.start_run(
                conn, JOB_NAME, {"query": query, "limit": limit, "ingredient": ingredient}
            )
    if not resumed:
        ids = list(pmc.search(query, limit))
        with engine.begin() as conn:
            queue.add_items(conn, run_id, ids)
            for pmcid in ids:
                conn.execute(CANDIDATE, {"ing": ingredient, "id": pmcid, "run": run_id})
        progress(f"run {run_id}: {len(ids)} articles to check")

    done = 0
    while True:
        with engine.begin() as conn:
            key = queue.claim_next(conn, run_id)
        if key is None:
            break
        try:
            outcome = process_article(engine, pmc, run_id, key)
            with engine.begin() as conn:
                queue.finish_item(conn, run_id, key, outcome)
        except Exception as exc:  # one bad record must not stop the run
            with engine.begin() as conn:
                queue.fail_item(conn, run_id, key, f"{type(exc).__name__}: {exc}", "pmc")
        done += 1
        if done % 50 == 0:
            progress(f"run {run_id}: {done} processed")

    with engine.begin() as conn:
        counts = queue.item_counts(conn, run_id)
        total = conn.execute(text("SELECT count(*) FROM raw.pmc_article")).scalar_one()
        stats: dict[str, Any] = {
            "job_run_id": run_id,
            "resumed": resumed,
            **counts,
            "raw_rows_total": int(total),
            "requests": pmc.requests_made,
            "retries": pmc.retries,
        }
        queue.finish_run(conn, run_id, stats)
    return stats
