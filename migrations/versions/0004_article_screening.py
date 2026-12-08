"""app.article_screening: relevance decisions for articles (rules, then the local LLM).

Keyed on (pmcid, content_hash, screener_version), so re-screening an unchanged article with the
same rules and prompt is skipped, and a new article version or a new screener is screened again.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-08
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE app.article_screening (
            screening_id      bigserial PRIMARY KEY,
            pmcid             text        NOT NULL,
            content_hash      char(64)    NOT NULL,
            screener_version  text        NOT NULL,
            rule_decision     text        NOT NULL
                              CHECK (rule_decision IN ('exclude', 'llm_check')),
            rule_reason       text,
            evidence_tags     text[]      NOT NULL DEFAULT '{}',
            llm_relevant      boolean,
            llm_study_type    text,
            llm_reason        text,
            model             text,
            relevant          boolean     NOT NULL,
            human_verdict     boolean,
            screened_at       timestamptz NOT NULL DEFAULT now(),
            UNIQUE (pmcid, content_hash, screener_version)
        )
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS app.article_screening")
