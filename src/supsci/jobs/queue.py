"""Job runs and work items in Postgres (ADR-013).

Workers claim items with FOR UPDATE SKIP LOCKED and a lease, so two workers never take the
same item and a crashed worker's items come back when the lease expires.
"""

import json
from typing import Any

from sqlalchemy import Connection, text

LEASE_SECONDS = 300
MAX_ATTEMPTS = 3


def start_run(conn: Connection, job_name: str, params: dict[str, Any]) -> int:
    return conn.execute(
        text(
            "INSERT INTO app.job_run (job_name, params) VALUES (:n, CAST(:p AS jsonb)) "
            "RETURNING job_run_id"
        ),
        {"n": job_name, "p": json.dumps(params)},
    ).scalar_one()


def latest_unfinished_run(conn: Connection, job_name: str) -> int | None:
    return conn.execute(
        text(
            "SELECT job_run_id FROM app.job_run WHERE job_name = :n AND status = 'running' "
            "ORDER BY job_run_id DESC LIMIT 1"
        ),
        {"n": job_name},
    ).scalar_one_or_none()


def add_items(conn: Connection, job_run_id: int, keys: list[str]) -> int:
    """Add work items; keys already in the run are ignored. Returns how many were added."""
    if not keys:
        return 0
    result = conn.execute(
        text(
            "INSERT INTO app.work_item (job_run_id, item_key) "
            "SELECT :r, k FROM unnest(CAST(:keys AS text[])) AS k "
            "ON CONFLICT (job_run_id, item_key) DO NOTHING"
        ),
        {"r": job_run_id, "keys": keys},
    )
    return result.rowcount


def claim_next(conn: Connection, job_run_id: int) -> str | None:
    """Lease one pending item (or one whose lease expired). Returns its key, or None if none."""
    return conn.execute(
        text(
            """
            UPDATE app.work_item SET status = 'leased', attempts = attempts + 1,
                   lease_until = now() + make_interval(secs => :lease), updated_at = now()
            WHERE work_item_id = (
                SELECT work_item_id FROM app.work_item
                WHERE job_run_id = :r
                  AND (status = 'pending' OR (status = 'leased' AND lease_until < now()))
                ORDER BY work_item_id
                FOR UPDATE SKIP LOCKED
                LIMIT 1
            )
            RETURNING item_key
            """
        ),
        {"r": job_run_id, "lease": LEASE_SECONDS},
    ).scalar_one_or_none()


def finish_item(conn: Connection, job_run_id: int, key: str, outcome: str) -> None:
    conn.execute(
        text(
            "UPDATE app.work_item SET status = 'done', outcome = :o, lease_until = NULL, "
            "updated_at = now() WHERE job_run_id = :r AND item_key = :k"
        ),
        {"r": job_run_id, "k": key, "o": outcome},
    )


def fail_item(conn: Connection, job_run_id: int, key: str, error: str, source: str) -> bool:
    """Record a failure. Returns True if the item is given up (written to failed_record)."""
    attempts = conn.execute(
        text("SELECT attempts FROM app.work_item WHERE job_run_id = :r AND item_key = :k"),
        {"r": job_run_id, "k": key},
    ).scalar_one()
    final = attempts >= MAX_ATTEMPTS
    conn.execute(
        text(
            "UPDATE app.work_item SET status = :s, last_error = :e, lease_until = NULL, "
            "updated_at = now() WHERE job_run_id = :r AND item_key = :k"
        ),
        {"r": job_run_id, "k": key, "e": error[:2000], "s": "failed" if final else "pending"},
    )
    if final:
        conn.execute(
            text(
                "INSERT INTO app.failed_record (job_run_id, source, item_key, error) "
                "VALUES (:r, :src, :k, :e)"
            ),
            {"r": job_run_id, "src": source, "k": key, "e": error[:2000]},
        )
    return final


def item_counts(conn: Connection, job_run_id: int) -> dict[str, int]:
    rows = conn.execute(
        text(
            "SELECT coalesce(outcome, status), count(*) FROM app.work_item "
            "WHERE job_run_id = :r GROUP BY 1"
        ),
        {"r": job_run_id},
    ).all()
    return {str(k): int(v) for k, v in rows}


def finish_run(conn: Connection, job_run_id: int, stats: dict[str, Any]) -> None:
    conn.execute(
        text(
            "UPDATE app.job_run SET status = :s, finished_at = now(), "
            "stats = CAST(:st AS jsonb) WHERE job_run_id = :r"
        ),
        {
            "r": job_run_id,
            "s": "succeeded",  # finished; per-item failures are in stats and failed_record
            "st": json.dumps(stats),
        },
    )
