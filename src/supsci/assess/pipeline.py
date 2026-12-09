"""One claim, end to end: compile -> retrieve (support + counter queries) -> stance -> rules.

The LLM extracts, labels and explains; `domain.verdict.decide` picks the verdict (ADR-014).
Every result carries its rule trace, the cited passages with their quotes, and the label
version it was checked against.
"""

from dataclasses import asdict, dataclass, field
from typing import Any

from sqlalchemy import Connection, text

from supsci.assess.claims import MODEL, compile_claim, rule_claim
from supsci.assess.stance import STANCE_VERSION, label_passage
from supsci.domain.applicability import dose_issue, form_issue
from supsci.domain.checks import unsupported_numbers
from supsci.domain.verdict import article_stances, decide
from supsci.llm.ollama import chat
from supsci.retrieval.search import search

PER_QUERY = 5  # passages from the support query and from the counter query

LABEL = text(
    """
    SELECT lv.dsld_id, lv.label_version_id, lv.brand_name, lv.full_name, lv.entry_date,
           (SELECT sum(li.amount_mg) FROM core.label_ingredient li
             WHERE li.label_version_id = lv.label_version_id AND li.ingredient = 'creatine'
               AND li.nested_order IS NULL) AS creatine_mg,
           (SELECT max(li.form) FROM core.label_ingredient li
             WHERE li.label_version_id = lv.label_version_id AND li.ingredient = 'creatine')
               AS creatine_form
    FROM core.label_version lv WHERE lv.dsld_id = :id AND lv.is_current
    """
)

EXPLAIN_SYSTEM = """Write two or three plain English sentences explaining a verdict on a
supplement claim, for a general reader. Use only the facts given. Do not add numbers that are
not in the facts. Do not give medical advice. Do not change the verdict."""


@dataclass
class Assessment:
    claim_text: str
    claim: dict[str, Any]
    label: dict[str, Any] | None
    verdict: str
    rule: str
    reason: str
    supporting: int
    contradicting: int
    indirect: int
    issues: list[str]
    passages: list[dict[str, Any]] = field(default_factory=lambda: list[dict[str, Any]]())
    explanation: str = ""
    explanation_checked: bool = False
    versions: dict[str, str] = field(default_factory=lambda: dict[str, str]())

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _ingredient_key(name: str) -> str | None:
    from supsci.ingredients import INGREDIENTS

    name = name.lower()
    for key, ing in INGREDIENTS.items():
        if key in name or ing.name in name:
            return key
    return None


def _as_float(value: object) -> float | None:
    return float(value) if isinstance(value, (int, float)) else None


def _queries(claim: dict[str, Any], text_: str, ingredient: str) -> tuple[str, str]:
    effects = claim.get("effects") or []
    topic = " ".join(
        (e.get("measure") or e.get("outcome") or "").replace("_", " ") for e in effects
    ).strip()
    support = f"{ingredient} supplementation {topic}. {text_}".strip()
    if effects and all(e.get("direction") == "no_difference" for e in effects):
        # The claim says "no effect": the opposite evidence is a study that found one.
        return support, f"{ingredient} supplementation improved {topic or text_}"
    counter = f"{ingredient} supplementation had no effect on {topic or text_}"
    return support, counter


def _explain(a: Assessment, model: str, num_gpu: int | None) -> tuple[str, bool]:
    quotes = [p["quote"] for p in a.passages if p["stance"] in ("supports", "contradicts")]
    facts = (
        f"Claim: {a.claim_text}\nVerdict: {a.verdict} ({a.reason}).\n"
        f"Human studies supporting: {a.supporting}; contradicting: {a.contradicting}; "
        f"animal or lab studies: {a.indirect}.\n"
        + (f"Applicability issues: {'; '.join(a.issues)}.\n" if a.issues else "")
        + "Quotes:\n"
        + "\n".join(f"- {q}" for q in quotes[:4])
    )
    out = chat(model, EXPLAIN_SYSTEM, facts, num_gpu=num_gpu, temperature=0.0).content.strip()
    sources = [facts, a.claim_text]
    if a.label:
        sources.append(str(a.label))
    if unsupported_numbers(out, sources):
        # The checker failed: fall back to a sentence built only from the counts.
        return (
            f"Verdict: {a.verdict}. Of the human studies found, {a.supporting} support the "
            f"claim and {a.contradicting} contradict it ({a.reason}).",
            False,
        )
    return out, True


def assess(
    conn: Connection,
    claim_text: str,
    *,
    dsld_id: int | None = None,
    extractor: str = "llm",
    model: str = MODEL,
    num_gpu: int | None = None,
    explain: bool = True,
) -> Assessment:
    claim = (
        compile_claim(claim_text, model=model, num_gpu=num_gpu)
        if extractor == "llm"
        else rule_claim(claim_text)
    )
    label = None
    if dsld_id is not None:
        row = conn.execute(LABEL, {"id": dsld_id}).mappings().first()
        label = {k: (str(v) if k == "entry_date" and v else v) for k, v in (row or {}).items()}
        label = label or None
    # A label claim often names no ingredient ("INCREASE MUSCLE STRENGTH"): take it from the label.
    ingredients = claim.get("ingredients") or (["creatine"] if label else [])
    form = claim.get("form") or (label or {}).get("creatine_form")
    assessable = bool(ingredients) and bool(claim.get("effects"))
    # Only ingredients in the registry have screened studies; searching the whole library for
    # another one finds papers about something else (a digestive-enzyme claim met protein papers).
    library_key = _ingredient_key(ingredients[0]) if ingredients else None
    covered = library_key is not None

    passages: list[dict[str, Any]] = []
    if assessable and covered:
        support_q, counter_q = _queries(claim, claim_text, ingredients[0])
        seen: set[int] = set()
        for q in (support_q, counter_q):
            for hit in search(conn, q, k=PER_QUERY + len(seen), ingredient=library_key):
                if hit.chunk_id in seen or len(passages) >= 2 * PER_QUERY:
                    continue
                seen.add(hit.chunk_id)
                tagged_human = not ({"animal", "in_vitro"} & set(hit.tags))
                lab = label_passage(claim_text, hit.text, model=model, num_gpu=num_gpu)
                passages.append(
                    {
                        "chunk_id": hit.chunk_id,
                        "pmcid": hit.pmcid,
                        "title": hit.title,
                        "year": hit.pub_year,
                        "section": hit.section_path,
                        "query": "support" if q == support_q else "counter",
                        **lab,
                        "human": tagged_human and lab["population"] in ("human", "unclear"),
                    }
                )

    articles = article_stances([(p["pmcid"], p["stance"], p["human"]) for p in passages])
    supporting_texts = [p["quote"] for p in passages if p["stance"] == "supports" and p["quote_ok"]]
    issues = [
        i
        for i in (
            dose_issue(_as_float((label or {}).get("creatine_mg"))),
            form_issue(form, supporting_texts),
        )
        if i
    ]
    v = decide(assessable, articles, issues, covered=covered or not assessable)
    a = Assessment(
        claim_text=claim_text,
        claim=claim,
        label=label,
        verdict=v.label,
        rule=v.rule,
        reason=v.reason,
        supporting=v.supporting,
        contradicting=v.contradicting,
        indirect=v.indirect,
        issues=v.issues,
        passages=passages,
        versions={
            "extractor": extractor,
            "model": model,
            "stance": STANCE_VERSION,
            "verdict_table": "v2",
        },
    )
    if explain:
        a.explanation, a.explanation_checked = _explain(a, model, num_gpu)
    return a
