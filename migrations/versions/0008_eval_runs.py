"""Evaluation runs and per-item results (M4).

Every `supsci evaluate` run stores its scores with the dataset hash, split, code commit and
model/prompt versions, so a number can always be traced to exactly what produced it.

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-09
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE eval.run (
            run_id bigserial PRIMARY KEY,
            suite text NOT NULL,
            dataset text NOT NULL,
            dataset_hash text NOT NULL,
            split text NOT NULL,
            code_commit text,
            versions jsonb NOT NULL,
            scores jsonb NOT NULL,
            started_at timestamptz NOT NULL,
            finished_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    op.execute(
        """
        CREATE TABLE eval.item_result (
            run_id bigint NOT NULL REFERENCES eval.run (run_id) ON DELETE CASCADE,
            item_id text NOT NULL,
            result jsonb NOT NULL,
            PRIMARY KEY (run_id, item_id)
        )
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE eval.item_result")
    op.execute("DROP TABLE eval.run")
