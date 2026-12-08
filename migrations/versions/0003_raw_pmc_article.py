"""Raw PMC articles: metadata plus JATS XML full text, append-only and content-hashed.

Only CC BY / CC0 articles are stored (ADR-003). A new content_hash (of metadata + XML) adds a
row; an unchanged article only moves last_seen_at.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-08
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE raw.pmc_article (
            raw_id          bigserial PRIMARY KEY,
            pmcid           text        NOT NULL,
            pmc_version     integer     NOT NULL,
            content_hash    char(64)    NOT NULL,
            source_version  text        NOT NULL,
            metadata        jsonb       NOT NULL,
            jats_xml        text        NOT NULL,
            first_seen_at   timestamptz NOT NULL DEFAULT now(),
            last_seen_at    timestamptz NOT NULL DEFAULT now(),
            job_run_id      bigint,
            UNIQUE (pmcid, content_hash)
        )
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS raw.pmc_article")
