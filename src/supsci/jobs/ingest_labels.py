"""ingest-labels: copy DSLD labels into raw.dsld_label, idempotently and resumably.

1. Start a job run (or resume the latest unfinished one with resume=True).
2. Search DSLD and add one work item per label ID.
3. Claim items one at a time; fetch the label; upsert by (dsld_id, content_hash):
   new label -> "inserted", changed label -> "new_version", unchanged -> "unchanged".
4. A label that keeps failing goes to app.failed_record; the run continues.
"""

import json
from collections.abc import Callable
from typing import Any

from sqlalchemy import Connection, Engine, text

from supsci.jobs import queue
from supsci.sources.dsld import SOURCE_VERSION, DsldClient, content_hash

JOB_NAME = "ingest-labels"
MAX_LINKED_ROUNDS = 3
SAME_PRODUCT_LINKS = ("Package size difference, same product", "Image difference, same product")

MISSING_LINKED = text(
    """
    SELECT DISTINCT (r ->> 'labelId') AS id
    FROM raw.dsld_label AS l
    CROSS JOIN LATERAL jsonb_array_elements(l.payload -> 'labelRelationships') AS r
    WHERE r ->> 'type' = ANY(:types)
      AND NOT EXISTS (
          SELECT 1 FROM raw.dsld_label AS x WHERE x.dsld_id = (r ->> 'labelId')::int
      )
    """
)


def missing_linked_ids(conn: Connection) -> list[str]:
    rows = conn.execute(MISSING_LINKED, {"types": list(SAME_PRODUCT_LINKS)}).scalars()
    return [str(r) for r in rows]


UPSERT = text(
    """
    WITH existing AS (
        SELECT EXISTS (SELECT 1 FROM raw.dsld_label WHERE dsld_id = :id) AS known
    ), up AS (
        INSERT INTO raw.dsld_label (dsld_id, content_hash, source_version, payload, job_run_id)
        VALUES (:id, :h, :sv, CAST(:payload AS jsonb), :run)
        ON CONFLICT (dsld_id, content_hash) DO UPDATE SET last_seen_at = now()
        RETURNING (xmax = 0) AS inserted
    )
    SELECT up.inserted, existing.known FROM up, existing
    """
)


def store_label(conn: Connection, run_id: int, label: dict[str, Any]) -> str:
    """Upsert one label. Returns 'inserted', 'new_version' or 'unchanged'."""
    row = conn.execute(
        UPSERT,
        {
            "id": int(label["id"]),
            "h": content_hash(label),
            "sv": SOURCE_VERSION,
            "payload": json.dumps(label, ensure_ascii=False),
            "run": run_id,
        },
    ).one()
    inserted, known = bool(row[0]), bool(row[1])
    if not inserted:
        return "unchanged"
    return "new_version" if known else "inserted"


def run_ingest_labels(
    engine: Engine,
    query: str = "creatine",
    limit: int = 500,
    *,
    resume: bool = False,
    with_linked: bool = False,
    client: DsldClient | None = None,
    progress: Callable[[str], None] = lambda _msg: None,
) -> dict[str, Any]:
    dsld = client or DsldClient()
    params = {"query": query, "limit": limit, "with_linked": with_linked}
    with engine.begin() as conn:
        run_id = queue.latest_unfinished_run(conn, JOB_NAME) if resume else None
        resumed = run_id is not None
        if run_id is None:
            run_id = queue.start_run(conn, JOB_NAME, params)
    if not resumed:
        ids = [str(i) for i in dsld.search_ids(query, limit)]
        with engine.begin() as conn:
            queue.add_items(conn, run_id, ids)
        progress(f"run {run_id}: {len(ids)} labels to fetch")
    else:
        progress(f"resuming run {run_id}")

    done = 0
    linked_rounds = 0
    while True:
        with engine.begin() as conn:
            key = queue.claim_next(conn, run_id)
            if key is None and with_linked and linked_rounds < MAX_LINKED_ROUNDS:
                # Also fetch the other versions of the same products (NIH links), so product
                # history is complete. Repeat, since a new label can link to further labels.
                linked_rounds += 1
                added = queue.add_items(conn, run_id, missing_linked_ids(conn))
                if added:
                    progress(f"run {run_id}: {added} linked same-product labels added")
                key = queue.claim_next(conn, run_id)
        if key is None:
            break
        try:
            label = dsld.get_label(int(key))
            with engine.begin() as conn:
                outcome = "not_found" if label is None else store_label(conn, run_id, label)
                queue.finish_item(conn, run_id, key, outcome)
        except Exception as exc:  # one bad record must not stop the run
            with engine.begin() as conn:
                queue.fail_item(conn, run_id, key, f"{type(exc).__name__}: {exc}", "dsld")
        done += 1
        if done % 50 == 0:
            progress(f"run {run_id}: {done} processed")

    with engine.begin() as conn:
        counts = queue.item_counts(conn, run_id)
        total_rows = conn.execute(text("SELECT count(*) FROM raw.dsld_label")).scalar_one()
        stats: dict[str, Any] = {
            "job_run_id": run_id,
            "resumed": resumed,
            **counts,
            "raw_rows_total": int(total_rows),
            "requests": dsld.http.requests_made,
            "retries": dsld.http.retries,
        }
        queue.finish_run(conn, run_id, stats)
    return stats
