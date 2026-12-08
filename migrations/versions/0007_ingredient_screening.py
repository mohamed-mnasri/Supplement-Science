"""Screening per ingredient (M5).

One article can be evidence for several ingredients (a creatine + beta-alanine trial), so
screening is recorded per ingredient, and `app.article_candidate` remembers which ingredient's
search found each article. Existing rows are all creatine.

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-08
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE app.article_screening ADD COLUMN ingredient text NOT NULL DEFAULT 'creatine'"
    )
    op.execute(
        "ALTER TABLE app.article_screening "
        "DROP CONSTRAINT article_screening_pmcid_content_hash_screener_version_key"
    )
    op.execute(
        "ALTER TABLE app.article_screening ADD CONSTRAINT article_screening_unique "
        "UNIQUE (ingredient, pmcid, content_hash, screener_version)"
    )
    op.execute(
        """
        CREATE TABLE app.article_candidate (
            ingredient  text        NOT NULL,
            pmcid       text        NOT NULL,
            job_run_id  bigint      REFERENCES app.job_run (job_run_id),
            found_at    timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (ingredient, pmcid)
        )
        """
    )
    op.execute(
        "INSERT INTO app.article_candidate (ingredient, pmcid) "
        "SELECT DISTINCT 'creatine', pmcid FROM raw.pmc_article"
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS app.article_candidate")
    op.execute("DELETE FROM app.article_screening WHERE ingredient <> 'creatine'")
    op.execute("ALTER TABLE app.article_screening DROP CONSTRAINT article_screening_unique")
    op.execute(
        "ALTER TABLE app.article_screening ADD CONSTRAINT "
        "article_screening_pmcid_content_hash_screener_version_key "
        "UNIQUE (pmcid, content_hash, screener_version)"
    )
    op.execute("ALTER TABLE app.article_screening DROP COLUMN ingredient")
