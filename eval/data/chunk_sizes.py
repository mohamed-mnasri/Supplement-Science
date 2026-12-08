"""Compare chunk sizes on the relevant articles, to choose the chunk size (M2 part 5).

Writes eval/data/chunk_sizes_m2.md: per size, how many chunks, their length spread, how many
are tiny, and one example section cut at each size so the trade-off can be read, not guessed.
Run: uv run python eval/data/chunk_sizes.py
"""

import statistics
from pathlib import Path

from sqlalchemy import create_engine, text

from supsci.config import get_settings
from supsci.retrieval.chunking import chunk_jats

SIZES = [(200, 30), (300, 50), (450, 75)]
EXAMPLE = "PMC7071320"
OUT = Path("eval/data/chunk_sizes_m2.md")

engine = create_engine(get_settings().database_url)
with engine.connect() as conn:
    rows = conn.execute(
        text(
            """
            SELECT a.pmcid, r.jats_xml FROM core.article a
            JOIN raw.pmc_article r ON r.raw_id = a.article_version_id
            JOIN app.article_screening s
              ON s.pmcid = a.pmcid AND s.content_hash = a.content_hash AND s.relevant
            WHERE s.screener_version = 'screen-v2'
            """
        )
    ).all()

lines = [
    "# Chunk size comparison (M2 part 5)",
    "",
    f"{len(rows)} relevant articles. Words are counted with spaces; one word is about 1.3 tokens.",
    "",
    "| Max words | Overlap | Chunks | Per article | Median words | 10th pct | Under 60 words |",
    "|---|---|---|---|---|---|---|",
]
examples: dict[int, list[str]] = {}
for max_words, overlap in SIZES:
    sizes: list[int] = []
    for r in rows:
        chunks = chunk_jats(r.jats_xml, max_words, overlap)
        sizes += [c.words for c in chunks if c.kind != "table"]
        if r.pmcid == EXAMPLE:
            examples[max_words] = [
                f"- [{c.words} words] {c.section_path}: {c.text[:160]}..."
                for c in chunks
                if c.kind == "section"
            ][:4]
    deciles = statistics.quantiles(sizes, n=10)
    lines.append(
        f"| {max_words} | {overlap} | {len(sizes)} | {len(sizes) / len(rows):.0f} | "
        f"{statistics.median(sizes):.0f} | {deciles[0]:.0f} | "
        f"{sum(s < 60 for s in sizes) / len(sizes):.0%} |"
    )
lines += ["", "Tables are one chunk each whatever the size, so they are left out above.", ""]
for max_words, ex in examples.items():
    lines += [f"## {EXAMPLE} at {max_words} words (first section chunks)", "", *ex, ""]
OUT.write_text("\n".join(lines), encoding="utf-8")
print("\n".join(lines[:12]))
