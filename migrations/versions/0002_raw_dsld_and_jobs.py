"""Raw DSLD labels (append-only, content-hashed) and job tracking tables.

raw.dsld_label: one row per distinct version of a label. A new content_hash adds a row; an
unchanged record only moves last_seen_at (ADR-012).
app.job_run / app.work_item / app.failed_record: resumable, idempotent jobs (ADR-013).

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-08
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE raw.dsld_label (
            raw_id          bigserial PRIMARY KEY,
            dsld_id         integer     NOT NULL,
            content_hash    char(64)    NOT NULL,
            source_version  text        NOT NULL,
            payload         jsonb       NOT NULL,
            first_seen_at   timestamptz NOT NULL DEFAULT now(),
            last_seen_at    timestamptz NOT NULL DEFAULT now(),
            job_run_id      bigint,
            UNIQUE (dsld_id, content_hash)
        )
        """
    )
    op.execute(
        """
        CREATE TABLE app.job_run (
            job_run_id   bigserial PRIMARY KEY,
            job_name     text        NOT NULL,
            params       jsonb       NOT NULL DEFAULT '{}',
            status       text        NOT NULL DEFAULT 'running'
                         CHECK (status IN ('running', 'succeeded', 'failed')),
            started_at   timestamptz NOT NULL DEFAULT now(),
            finished_at  timestamptz,
            stats        jsonb       NOT NULL DEFAULT '{}'
        )
        """
    )
    op.execute(
        """
        CREATE TABLE app.work_item (
            work_item_id  bigserial PRIMARY KEY,
            job_run_id    bigint      NOT NULL REFERENCES app.job_run ON DELETE CASCADE,
            item_key      text        NOT NULL,
            status        text        NOT NULL DEFAULT 'pending'
                          CHECK (status IN ('pending', 'leased', 'done', 'failed')),
            attempts      integer     NOT NULL DEFAULT 0,
            lease_until   timestamptz,
            outcome       text,
            last_error    text,
            updated_at    timestamptz NOT NULL DEFAULT now(),
            UNIQUE (job_run_id, item_key)
        )
        """
    )
    op.execute("CREATE INDEX work_item_pending ON app.work_item (job_run_id, status)")
    op.execute(
        """
        CREATE TABLE app.failed_record (
            failed_record_id  bigserial PRIMARY KEY,
            job_run_id        bigint      REFERENCES app.job_run ON DELETE CASCADE,
            source            text        NOT NULL,
            item_key          text        NOT NULL,
            error             text        NOT NULL,
            payload_hash      char(64),
            created_at        timestamptz NOT NULL DEFAULT now()
        )
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS app.failed_record")
    op.execute("DROP TABLE IF EXISTS app.work_item")
    op.execute("DROP TABLE IF EXISTS app.job_run")
    op.execute("DROP TABLE IF EXISTS raw.dsld_label")
