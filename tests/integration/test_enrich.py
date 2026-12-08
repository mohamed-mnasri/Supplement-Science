"""A crashed enrich run resumes without embedding any chunk twice (no Ollama: fake embedder)."""

import pytest
from sqlalchemy import create_engine, text

from supsci.config import get_settings
from supsci.jobs import enrich
from supsci.retrieval.chunking import CHUNKER_VERSION

pytestmark = pytest.mark.integration

PREFIX = "TESTCHUNK"


@pytest.fixture
def engine():
    eng = create_engine(get_settings().database_url)
    with eng.begin() as conn:
        conn.execute(text("DELETE FROM app.chunk WHERE pmcid LIKE :p"), {"p": PREFIX + "%"})
        for i in range(10):
            conn.execute(
                text(
                    "INSERT INTO app.chunk (pmcid, content_hash, chunker_version, chunk_index, "
                    "kind, section_path, text, word_count) "
                    "VALUES (:p, repeat('a', 64), :cv, :i, 'section', 'Results', 'Rose.', 1)"
                ),
                {"p": PREFIX + "1", "cv": CHUNKER_VERSION, "i": i},
            )
    yield eng
    with eng.begin() as conn:
        conn.execute(text("DELETE FROM app.chunk WHERE pmcid LIKE :p"), {"p": PREFIX + "%"})


def test_crash_then_resume_embeds_each_chunk_once(engine, monkeypatch) -> None:
    calls: list[int] = []

    def crashing(model: str, texts: list[str]) -> list[list[float]]:
        calls.append(len(texts))
        if len(calls) == 2:
            raise ConnectionError("Ollama went away")
        return [[0.1] * 1024 for _ in texts]

    monkeypatch.setattr(enrich, "embed", crashing)
    with pytest.raises(ConnectionError):
        enrich.run_enrich(engine, batch_size=4, chunk_step=False, only_prefix=PREFIX)

    count = "SELECT count(embedding) FROM app.chunk WHERE pmcid LIKE :p"
    with engine.connect() as conn:
        assert conn.execute(text(count), {"p": PREFIX + "%"}).scalar_one() == 4  # batch 1 kept

    seen: list[int] = []

    def working(model: str, texts: list[str]) -> list[list[float]]:
        seen.append(len(texts))
        return [[0.2] * 1024 for _ in texts]

    monkeypatch.setattr(enrich, "embed", working)
    stats = enrich.run_enrich(engine, batch_size=4, chunk_step=False, only_prefix=PREFIX)
    assert stats["chunks_embedded"] == 6 and sum(seen) == 6  # only the 6 left, none twice
    with engine.connect() as conn:
        assert conn.execute(text(count), {"p": PREFIX + "%"}).scalar_one() == 10
