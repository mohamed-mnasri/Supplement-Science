"""screen-articles: decide which stored articles are relevant evidence (architecture 5.1).

1. Rules (src/supsci/domain/screening.py) exclude clear non-studies and tag animal, in-vitro,
   review and trial articles.
2. The local LLM reads title + abstract of the rest and answers with JSON: relevant or not,
   study type, one-line reason.
3. Results go to app.article_screening, keyed on the article's content hash and the screener
   version, so unchanged articles are not screened twice. A person spot-checks a sample
   (human_verdict), which is how we learn whether the screener can be trusted.
"""

import json
from collections.abc import Callable
from typing import Any, Literal

from pydantic import BaseModel, Field
from sqlalchemy import Engine, text

from supsci.domain.screening import screen_rules
from supsci.ingredients import get as get_ingredient
from supsci.llm.ollama import chat

SCREENER_VERSION = "screen-v2"
DEFAULT_MODEL = "qwen3.5:4b"

SYSTEM = """You screen research articles for an evidence database about creatine
supplementation and exercise, muscle or physical performance.

An article is RELEVANT if it reports results on, or reviews, the effects of taking creatine itself
(alone or in a multi-ingredient product), in humans or animals, on any outcome. Cognitive,
clinical and ageing outcomes count.
NOT relevant: another substance that changes the body's own creatine levels (for example
arginine or guanidinoacetic acid raising muscle creatine); creatine only as a blood or urine
marker (creatine kinase, creatinine); articles about something else that mention creatine in
passing; study protocols with no results yet; surveys of who uses supplements that measure no
effect of creatine.

Answer with JSON only: relevant (true/false), study_type, reason (one short sentence)."""


class ScreenAnswer(BaseModel):
    relevant: bool
    study_type: Literal[
        "human_trial", "human_observational", "review", "animal", "in_vitro", "other"
    ]
    reason: str = Field(description="One short sentence.")


PENDING = text(
    """
    SELECT a.pmcid, a.content_hash, a.title, a.abstract, a.article_type
    FROM core.article AS a
    JOIN app.article_candidate AS c ON c.pmcid = a.pmcid AND c.ingredient = :ing
    WHERE NOT EXISTS (
        SELECT 1 FROM app.article_screening AS s
        WHERE s.pmcid = a.pmcid AND s.content_hash = a.content_hash
          AND s.screener_version = :v AND s.ingredient = :ing
    )
    ORDER BY a.pmcid
    LIMIT :limit
    """
)

INSERT = text(
    """
    INSERT INTO app.article_screening
        (ingredient, pmcid, content_hash, screener_version, rule_decision, rule_reason,
         evidence_tags, llm_relevant, llm_study_type, llm_reason, model, relevant)
    VALUES (:ing, :pmcid, :h, :v, :rd, :rr, :tags, :lr, :lst, :lre, :model, :relevant)
    ON CONFLICT (ingredient, pmcid, content_hash, screener_version) DO NOTHING
    """
)


def system_prompt(ingredient: str) -> str:
    if ingredient == "creatine":
        return SYSTEM  # the prompt screen-v2 was tuned and checked with
    ing = get_ingredient(ingredient)
    return (
        f"You screen research articles for an evidence database about {ing.name} as a "
        f"supplement.\nAn article is RELEVANT if it reports results on, or reviews, "
        f"{ing.relevant}.\nNOT relevant: {ing.not_relevant}; study protocols without results.\n"
        "Answer with JSON only: relevant (true/false), study_type, reason (one short sentence)."
    )


def ask_llm(
    model: str, title: str, abstract: str | None, num_gpu: int | None, ingredient: str = "creatine"
) -> ScreenAnswer:
    user = f"Title: {title}\n\nAbstract: {(abstract or '(no abstract)')[:2500]}"
    result = chat(
        model,
        system_prompt(ingredient),
        user,
        schema=ScreenAnswer.model_json_schema(),
        num_gpu=num_gpu,
    )
    return ScreenAnswer.model_validate_json(result.content)


def run_screen_articles(
    engine: Engine,
    *,
    model: str = DEFAULT_MODEL,
    limit: int = 2000,
    num_gpu: int | None = 18,
    ingredient: str = "creatine",
    progress: Callable[[str], None] = lambda _msg: None,
) -> dict[str, Any]:
    with engine.connect() as conn:
        todo = conn.execute(
            PENDING, {"v": SCREENER_VERSION, "limit": limit, "ing": ingredient}
        ).all()
    progress(f"{len(todo)} articles to screen")
    counts: dict[str, int] = {"excluded_by_rule": 0, "relevant": 0, "not_relevant": 0, "errors": 0}
    for n, a in enumerate(todo, 1):
        rule = screen_rules(a.title, a.abstract, a.article_type, ingredient)
        row: dict[str, Any] = {
            "ing": ingredient,
            "pmcid": a.pmcid,
            "h": a.content_hash,
            "v": SCREENER_VERSION,
            "rd": rule.decision,
            "rr": rule.reason,
            "tags": rule.tags,
            "lr": None,
            "lst": None,
            "lre": None,
            "model": None,
            "relevant": False,
        }
        if rule.decision == "exclude":
            counts["excluded_by_rule"] += 1
        else:
            try:
                ans = ask_llm(model, a.title, a.abstract, num_gpu, ingredient)
            except Exception as exc:  # leave it unscreened; the next run retries it
                counts["errors"] += 1
                progress(f"{a.pmcid}: {type(exc).__name__}: {exc}")
                continue
            row |= {
                "lr": ans.relevant,
                "lst": ans.study_type,
                "lre": ans.reason,
                "model": model,
                "relevant": ans.relevant,
            }
            counts["relevant" if ans.relevant else "not_relevant"] += 1
        with engine.begin() as conn:
            conn.execute(INSERT, row)
        if n % 25 == 0:
            progress(f"{n}/{len(todo)} screened: {json.dumps(counts)}")
    return counts
