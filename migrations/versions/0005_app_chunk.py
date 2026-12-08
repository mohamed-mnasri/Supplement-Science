"""app.chunk: pieces of relevant articles with their BGE-M3 embeddings (ADR-017).

One row per (pmcid, content_hash, chunker_version, chunk_index), so a re-run adds nothing and a
new article version or chunker version gets its own rows. `embedding` stays null until the
enrich job fills it, which makes a crashed run resumable without duplicate embeddings.

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-08
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE app.chunk (
            chunk_id          bigserial PRIMARY KEY,
            pmcid             text        NOT NULL,
            content_hash      char(64)    NOT NULL,
            chunker_version   text        NOT NULL,
            chunk_index       integer     NOT NULL,
            kind              text        NOT NULL CHECK (kind IN ('abstract', 'section', 'table')),
            section_path      text        NOT NULL,
            text              text        NOT NULL,
            word_count        integer     NOT NULL,
            embedding         vector(1024),
            embedding_model   text,
            created_at        timestamptz NOT NULL DEFAULT now(),
            embedded_at       timestamptz,
            UNIQUE (pmcid, content_hash, chunker_version, chunk_index)
        )
        """
    )
    op.execute("CREATE INDEX chunk_needs_embedding ON app.chunk (chunk_id) WHERE embedding IS NULL")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS app.chunk")
