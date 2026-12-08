"""Write a spot-check sheet for the article screener: 20 kept and 20 dropped, at random.

Run: uv run python eval/data/screening_sample.py
Output: docs/learning/m2-screening-check.md (a reviewer marks each one right or wrong; kept out of the repository).
"""

from pathlib import Path

from sqlalchemy import create_engine, text

from supsci.config import get_settings
from supsci.jobs.screen_articles import SCREENER_VERSION

OUT = Path(__file__).parents[2] / "docs" / "learning" / "m2-screening-check.md"

QUERY = text(
    """
    SELECT s.pmcid, s.relevant, s.rule_reason, s.llm_study_type, s.llm_reason, s.evidence_tags,
           a.title, left(a.abstract, 600) AS abstract
    FROM app.article_screening s JOIN core.article a USING (pmcid)
    WHERE s.screener_version = :v AND s.relevant = :rel
    ORDER BY md5(s.pmcid || 'spot-check') LIMIT 20
    """
)


def main() -> None:
    engine = create_engine(get_settings().database_url)
    lines = [
        "# M2 screening spot check",
        "",
        "The screener decided which papers are about taking creatine. Check 40 of its decisions:",
        "20 it kept and 20 it dropped. For each, write **ok** or **wrong** after 'Your verdict'.",
        "A paper should be kept if it reports results on, or reviews, the effects of taking",
        "creatine (alone or in a product), in people or animals, on any outcome.",
        "",
    ]
    with engine.connect() as conn:
        for rel, heading in ((True, "Kept"), (False, "Dropped")):
            lines += [f"## {heading}", ""]
            for r in conn.execute(QUERY, {"v": SCREENER_VERSION, "rel": rel}):
                why = r.rule_reason or f"model: {r.llm_study_type}, {r.llm_reason}"
                lines += [
                    f"### {r.pmcid}: {r.title}",
                    "",
                    f"> {r.abstract or '(no abstract)'}...",
                    "",
                    f"- Decision: **{'kept' if r.relevant else 'dropped'}** ({why})",
                    f"- Tags: {', '.join(r.evidence_tags) or '-'}",
                    "- Your verdict: ",
                    "",
                ]
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(OUT)


if __name__ == "__main__":
    main()
