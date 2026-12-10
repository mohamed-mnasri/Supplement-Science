"""Stance labels: does a passage support or contradict the claim? (LLM, then code checks).

The model reads one passage and the claim and answers in JSON: stance, a word-for-word quote that
backs it, and who was studied. Code then checks the quote really is in the passage
(`domain.checks.quote_found`); a label with a quote that is not there is discarded.
"""

from typing import Literal

from pydantic import BaseModel, Field, ValidationError

from supsci.domain.checks import quote_found
from supsci.llm.ollama import chat

STANCE_VERSION = "stance-v7"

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
    finding = None
    if stance in ("supports", "contradicts") and ingredient:
        finding = extract_finding(answer.quote, passage, ingredient, model=model, num_gpu=num_gpu)
    return {
        "stance": stance,
        "finding": finding,
        "first_stance": answer.stance if ok else "neutral",
        "raw_stance": answer.stance,
        "quote": answer.quote,
        "population": answer.population,
        "quote_ok": ok,
    }


FINDING_SYSTEM = """You read one sentence from a research paper (with the text just before it) and
record the finding it reports about the named supplement. Answer with JSON only. Do not guess:
use "unclear" when the sentence does not say.
- outcome: the thing that was measured, in a few words copied from the sentence
  (e.g. "bench press 1RM", "maximal aerobic fitness", "muscle creatine content").
- intervention:
  "supplement_alone": the supplement compared with placebo, no supplement or training alone,
    or a general statement about the supplement's effect;
  "added_to_other": the supplement plus something compared with that same thing alone
    (creatine plus whey versus whey), which still isolates the supplement;
  "combination": a mix compared with placebo, or the supplement plus something compared with
    the supplement alone (creatine plus beta-alanine versus creatine);
  "other_supplement": the finding is about a different substance;
  "stopped": what happens after the supplement is stopped (cessation, washout);
  "form_comparison": one form of the supplement compared with another form
    (creatine HCl versus creatine monohydrate);
  "unclear".
- result:
  "benefit": the supplement group did better than the comparison group, or the sentence
    states as a fact that the supplement improves the outcome ("creatine can help athletes
    recover", "it is well established that creatine increases strength"); for
    form_comparison: the non-monohydrate form did better;
  "harm": the supplement group did worse (for form_comparison: the non-monohydrate form did
    worse);
  "no_difference": no significant difference between groups, or a statement that the
    supplement has no effect or no adverse effect ("has no meaningful effect on muscle damage",
    "no adverse effects on kidney function");
  "within_group_only": improvement from baseline within the supplement group, with no
    significant difference from the comparison group or no comparison reported;
  "unclear": no result, a method, mechanism, hypothesis or recommendation, or a hedged
    statement ("may", "might", "suggests", "it is speculated").
- scope: "single_study" if it reports one study's result (including "Smith et al. found");
  "summary" if it sums up many studies, a review or a meta-analysis ("most studies show",
  "the pooled results", "after 20 years of research").

Examples:
Sentence: Overall, co-supplementation failed to improve maximal aerobic fitness beyond the
effects of training alone.
{"outcome": "maximal aerobic fitness", "intervention": "combination", "result": "no_difference",
 "scope": "single_study"}
Sentence: Cessation of creatine supplementation was found to have no effect on strength or lean
tissue mass.
{"outcome": "strength, lean tissue mass", "intervention": "stopped", "result": "no_difference",
 "scope": "single_study"}
Sentence: Repeated-sprint time improved within the Cr group but not placebo; however, a
significant between-group treatment effect was not found.
{"outcome": "repeated-sprint time", "intervention": "supplement_alone",
 "result": "within_group_only", "scope": "single_study"}
Sentence: Cr supplementation led to greater improvements in bench press and full squat strength
compared to placebo.
{"outcome": "bench press, squat strength", "intervention": "supplement_alone", "result": "benefit",
 "scope": "single_study"}
Sentence: Analyzing all included RCTs showed no significant change in muscle strength gains with
whey protein supplementation.
{"outcome": "muscle strength", "intervention": "other_supplement", "result": "no_difference",
 "scope": "summary"}
Sentence: A buffered form of creatine did not promote greater changes in muscle creatine content
than creatine monohydrate.
{"outcome": "muscle creatine content", "intervention": "form_comparison",
 "result": "no_difference", "scope": "single_study"}"""


class Finding(BaseModel):
    outcome: str
    intervention: Literal[
        "supplement_alone",
        "added_to_other",
        "combination",
        "other_supplement",
        "stopped",
        "form_comparison",
        "unclear",
    ]
    result: Literal["benefit", "harm", "no_difference", "within_group_only", "unclear"]
    scope: Literal["single_study", "summary"]


CONTEXT_WORDS = 80  # words of text before the quote, so the model sees who and what


def _before(quote: str, passage: str) -> str:
    at = passage.find(quote[:60])
    if at <= 0:
        return ""
    return " ".join(passage[:at].split()[-CONTEXT_WORDS:])


def extract_finding(
    quote: str,
    passage: str,
    ingredient: str,
    *,
    model: str,
    num_gpu: int | None = None,
) -> dict[str, str] | None:
    """What the quoted sentence reports, as narrow fields; code decides what it means.

    Replaces the stance-v5 re-check (same single call per labelled passage): instead of asking
    the small model to judge the claim, it records outcome, intervention and result, and the
    eligibility rules (`domain.eligibility`) decide whether and how the finding counts.
    """
    context = _before(quote, passage)
    res = chat(
        model,
        FINDING_SYSTEM,
        f"Supplement: {ingredient}\n"
        + (f"Text before: {context}\n" if context else "")
        + f"Sentence: {quote}",
        schema=Finding.model_json_schema(),
        num_gpu=num_gpu,
    )
    try:
        return Finding.model_validate_json(res.content).model_dump()
    except ValidationError:
        return None
