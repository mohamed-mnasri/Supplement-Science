"""Full-text search column on app.chunk (ADR-017: hybrid retrieval).

`tsv` is computed by Postgres from the heading path and text with the English configuration
(stemming: "supplementation" and "supplemented" match "supplement"), and a GIN index makes the
keyword search fast.

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-08
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE app.chunk ADD COLUMN tsv tsvector
        GENERATED ALWAYS AS (to_tsvector('english', section_path || ' ' || text)) STORED
        """
    )
    op.execute("CREATE INDEX chunk_tsv ON app.chunk USING gin (tsv)")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS app.chunk_tsv")
    op.execute("ALTER TABLE app.chunk DROP COLUMN IF EXISTS tsv")
