"""enrich: chunk the relevant articles and embed the chunks with BGE-M3 (ADR-017).

Step 1 (chunk): every article the screener kept, at its current content hash, is cut into
chunks unless chunks for that hash and chunker version already exist.
Step 2 (embed): chunks with no embedding yet are embedded in batches through Ollama. Each batch
is committed on its own, so a crashed run simply continues with the chunks still empty, and no
chunk is ever embedded twice.
"""

from collections.abc import Callable
from typing import Any

from sqlalchemy import Engine, text

from supsci.llm.ollama import embed
from supsci.retrieval.chunking import CHUNKER_VERSION, chunk_jats

EMBED_MODEL = "bge-m3"

TO_CHUNK = text(
    """
    SELECT a.pmcid, a.content_hash, r.jats_xml
    FROM core.article AS a
    JOIN raw.pmc_article AS r ON r.raw_id = a.article_version_id
    WHERE EXISTS (
          SELECT 1 FROM app.article_screening AS s
          WHERE s.pmcid = a.pmcid AND s.content_hash = a.content_hash AND s.relevant
            AND s.screener_version = :screener
      )
      AND NOT EXISTS (
          SELECT 1 FROM app.chunk c
          WHERE c.pmcid = a.pmcid AND c.content_hash = a.content_hash
            AND c.chunker_version = :cv
      )
    ORDER BY a.pmcid
    """
)

INSERT_CHUNK = text(
    """
    INSERT INTO app.chunk
        (pmcid, content_hash, chunker_version, chunk_index, kind, section_path, text, word_count)
    VALUES (:pmcid, :h, :cv, :i, :kind, :path, :text, :words)
    ON CONFLICT (pmcid, content_hash, chunker_version, chunk_index) DO NOTHING
    """
)

NEXT_BATCH = text(
    """
    SELECT chunk_id, section_path, text FROM app.chunk
    WHERE embedding IS NULL AND chunker_version = :cv
      AND (CAST(:prefix AS text) IS NULL OR pmcid LIKE :prefix || '%')
    ORDER BY chunk_id LIMIT :n
    FOR UPDATE SKIP LOCKED
    """
)

SET_EMBEDDING = text(
    "UPDATE app.chunk SET embedding = CAST(:v AS vector), "
    "embedding_model = :m, embedded_at = now() WHERE chunk_id = :id"
)


def run_enrich(
    engine: Engine,
    *,
    screener_version: str = "screen-v2",
    max_words: int = 300,
    overlap: int = 50,
    batch_size: int = 16,
    chunk_step: bool = True,
    only_prefix: str | None = None,
    progress: Callable[[str], None] = lambda _msg: None,
) -> dict[str, Any]:
    stats: dict[str, Any] = {"articles_chunked": 0, "chunks_added": 0, "chunks_embedded": 0}
    stats["parse_errors"] = 0
    todo: list[Any] = []
    if chunk_step:
        with engine.connect() as conn:
            todo = list(
                conn.execute(TO_CHUNK, {"screener": screener_version, "cv": CHUNKER_VERSION})
            )
    progress(f"{len(todo)} articles to chunk")
    for a in todo:
        try:
            chunks = chunk_jats(a.jats_xml, max_words, overlap)
        except Exception as exc:  # malformed XML: report, keep going
            stats["parse_errors"] += 1
            progress(f"{a.pmcid}: {type(exc).__name__}: {exc}")
            continue
        with engine.begin() as conn:
            for c in chunks:
                conn.execute(
                    INSERT_CHUNK,
                    {
                        "pmcid": a.pmcid,
                        "h": a.content_hash,
                        "cv": CHUNKER_VERSION,
                        "i": c.index,
                        "kind": c.kind,
                        "path": c.section_path,
                        "text": c.text,
                        "words": c.words,
                    },
                )
        stats["articles_chunked"] += 1
        stats["chunks_added"] += len(chunks)

    while True:
        with engine.begin() as conn:
            batch = conn.execute(
                NEXT_BATCH, {"cv": CHUNKER_VERSION, "n": batch_size, "prefix": only_prefix}
            ).all()
            if not batch:
                break
            # The section heading goes in front of the text, so the vector knows the context.
            vectors = embed(EMBED_MODEL, [f"{b.section_path}\n{b.text}" for b in batch])
            for b, v in zip(batch, vectors, strict=True):
                vector = "[" + ",".join(f"{x:.7g}" for x in v) + "]"
                conn.execute(SET_EMBEDDING, {"v": vector, "m": EMBED_MODEL, "id": b.chunk_id})
        stats["chunks_embedded"] += len(batch)
        if stats["chunks_embedded"] % 800 < batch_size:
            progress(f"{stats['chunks_embedded']} chunks embedded")
    return stats
