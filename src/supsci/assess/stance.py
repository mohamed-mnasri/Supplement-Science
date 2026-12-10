"""Stance labels: does a passage support or contradict the claim? (LLM, then code checks).

The model reads one passage and the claim and answers in JSON: stance, a word-for-word quote that
backs it, and who was studied. Code then checks the quote really is in the passage
(`domain.checks.quote_found`); a label with a quote that is not there is discarded.
"""

from typing import Literal

from pydantic import BaseModel, Field, ValidationError

from supsci.domain.checks import quote_found
from supsci.llm.ollama import chat

STANCE_VERSION = "stance-v5"

SYSTEM = """You check one claim about a supplement against one passage from a research paper.
Answer with JSON only.
- stance: decide only from results the passage reports for the outcome the claim is about
  (the claimed outcomes are listed with the claim).
  "supports": a study or review result shows that outcome changes the way the claim says.
  "contradicts": a study or review result for that same outcome shows no effect or the
  opposite, in a comparable setting (supplement compared with no supplement or placebo).
  "neutral": everything else on the topic: results for other outcomes (fat mass is not
  strength, muscle damage is not strength), studies of a different setting (the supplement
  without the training the claim relies on, a disease population for a claim about healthy
  people), general safety statements, mechanisms, methods, background, recommendations.
  "not_relevant": the passage is about something else.
  If the claim itself says there is no difference, a result showing no difference supports
  it and a result showing a clear effect contradicts it.
- Judge the effect claimed, not the product. A passage on creatine monohydrate can support a
  claim about creatine.
- quote: copy the one sentence from the passage that best shows the stance, word for word.
  Empty string if stance is not_relevant.
- population: "human", "animal", "in_vitro" or "unclear", for the study the quote reports."""


class StanceAnswer(BaseModel):
    stance: Literal["supports", "contradicts", "neutral", "not_relevant"]
    quote: str = Field(description="One sentence copied word for word from the passage.")
    population: Literal["human", "animal", "in_vitro", "unclear"]


MAX_PASSAGE_WORDS = 700  # big tables would overflow the 4,096-token context


def _clip(passage: str) -> str:
    words = passage.split()
    return passage if len(words) <= MAX_PASSAGE_WORDS else " ".join(words[:MAX_PASSAGE_WORDS])


def label_passage(
    claim_text: str,
    passage: str,
    *,
    model: str,
    num_gpu: int | None = None,
    outcomes: list[str] | None = None,
    ingredient: str | None = None,
    claims_no_difference: bool = False,
) -> dict[str, object]:
    claimed = f"\nClaimed outcomes: {', '.join(outcomes)}" if outcomes else ""
    res = chat(
        model,
        SYSTEM,
        f"Claim: {claim_text}{claimed}\n\nPassage:\n{_clip(passage)}",
        schema=StanceAnswer.model_json_schema(),
        num_gpu=num_gpu,
    )
    try:
        answer = StanceAnswer.model_validate_json(res.content)
    except ValidationError:
        return {
            "stance": "not_relevant",
            "quote": "",
            "population": "unclear",
            "quote_ok": False,
            "raw_stance": "invalid_json",
        }
    ok = answer.stance == "not_relevant" or quote_found(answer.quote, passage)
    stance = answer.stance if ok else "neutral"
    if stance in ("supports", "contradicts") and ingredient and outcomes:
        stance = verify_quote(
            answer.quote,
            ingredient,
            outcomes,
            model=model,
            num_gpu=num_gpu,
            claims_no_difference=claims_no_difference,
        )
    return {
        "stance": stance,
        "first_stance": answer.stance if ok else "neutral",
        "raw_stance": answer.stance,
        "quote": answer.quote,
        "population": answer.population,
        "quote_ok": ok,
    }


VERIFY_SYSTEM = """You read one sentence from a research paper and say what result it reports.
Answer with JSON only.
- result: "improved" if the sentence reports that the named supplement improved or increased
  the named outcome (compared with placebo, no supplement, or training alone);
  "no_effect" if it reports no difference, no significant effect, or a worse result for that
  same outcome, in a comparison of the supplement against placebo or no supplement;
  "other" in every other case, including:
  - a different outcome (aerobic fitness or VO2max is not power or strength; bone density,
    fat mass, kidney function or muscle damage are not strength, power or muscle mass);
  - a combination compared with one supplement alone (creatine plus beta-alanine versus
    creatine), or a different supplement;
  - what happens after the supplement is stopped;
  - mechanisms, methods, recommendations, opinions, or no result."""


class VerifyAnswer(BaseModel):
    result: Literal["improved", "no_effect", "other"]


def verify_quote(
    quote: str,
    ingredient: str,
    outcomes: list[str],
    *,
    model: str,
    num_gpu: int | None = None,
    claims_no_difference: bool = False,
) -> str:
    """Second, narrower check of a supports/contradicts label: one sentence, one question.

    The first pass reads a whole passage and often mislabels a sentence that plainly reports a
    benefit (or a result for another supplement). Asking only "what does this sentence report
    about <ingredient> and <outcome>?" is a task the small model does far more reliably, and its
    answer decides the stance.
    """
    res = chat(
        model,
        VERIFY_SYSTEM,
        f"Supplement: {ingredient}\nOutcome: {' or '.join(outcomes)}\n\nSentence: {quote}",
        schema=VerifyAnswer.model_json_schema(),
        num_gpu=num_gpu,
    )
    try:
        result = VerifyAnswer.model_validate_json(res.content).result
    except ValidationError:
        return "neutral"
    if result == "other":
        return "neutral"
    improved = result == "improved"
    return "supports" if improved != claims_no_difference else "contradicts"
