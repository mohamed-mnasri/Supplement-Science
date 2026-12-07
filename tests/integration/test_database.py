"""Needs the Compose database with migrations applied:
docker compose up -d; uv run alembic upgrade head; uv run pytest -m integration
"""

import pytest
from sqlalchemy import create_engine, text

from supsci.config import get_settings

pytestmark = pytest.mark.integration


def test_pgvector_installed_and_schemas_exist() -> None:
    engine = create_engine(get_settings().database_url)
    with engine.connect() as conn:
        vec = conn.execute(
            text("SELECT extversion FROM pg_extension WHERE extname = 'vector'")
        ).scalar_one_or_none()
        schemas = set(
            conn.execute(text("SELECT schema_name FROM information_schema.schemata")).scalars()
        )
        distance = conn.execute(text("SELECT '[1,2,3]'::vector <=> '[1,2,4]'::vector")).scalar_one()
    assert vec is not None
    assert {"raw", "app", "eval"} <= schemas
    assert 0 < distance < 0.01
