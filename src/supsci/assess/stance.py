"""Stance labels: does a passage support or contradict the claim? (LLM, then code checks).

The model reads one passage and the claim and answers in JSON: stance, a word-for-word quote that
backs it, and who was studied. Code then checks the quote really is in the passage
(`domain.checks.quote_found`); a label with a quote that is not there is discarded.
"""

from typing import Literal

from pydantic import BaseModel, Field, ValidationError

from supsci.domain.checks import quote_found
from supsci.llm.ollama import chat

STANCE_VERSION = "stance-v2"

SYSTEM = """You check one claim about a supplement against one passage from a research paper.
Answer with JSON only.
- stance: "supports" if the passage reports results that agree with what the claim says;
  "contradicts" if its results disagree with it. Usually the claim says there is an effect, so a
  result showing no effect or the opposite contradicts it. If the claim itself says there is no
  difference (for example "equal gains with and without the supplement"), a result showing no
  difference supports it and a result showing a clear effect contradicts it.
  "neutral" if it is about the topic but reports no result for this effect (background,
  methods, mechanisms, recommendations without data); "not_relevant" if it is about something else.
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
    claim_text: str, passage: str, *, model: str, num_gpu: int | None = None
) -> dict[str, object]:
    res = chat(
        model,
        SYSTEM,
        f"Claim: {claim_text}\n\nPassage:\n{_clip(passage)}",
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
    return {
        "stance": answer.stance if ok else "neutral",
        "raw_stance": answer.stance,
        "quote": answer.quote,
        "population": answer.population,
        "quote_ok": ok,
    }
