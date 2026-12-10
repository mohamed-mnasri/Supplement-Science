"""One claim, end to end: compile -> retrieve (support + counter queries) -> stance -> rules.

The LLM extracts, labels and explains; `domain.verdict.decide` picks the verdict (ADR-014).
Every result carries its rule trace, the cited passages with their quotes, and the label
version it was checked against.
"""

import os
import re
from dataclasses import asdict, dataclass, field
from typing import Any

from sqlalchemy import Connection, text

from supsci.assess.claims import MODEL, compile_claim, rule_claim
from supsci.assess.stance import STANCE_VERSION, label_passage
from supsci.domain.applicability import (
    claim_specifics,
    dose_issue,
    form_issue,
    is_form_claim,
    normalize_form,
)
from supsci.domain.checks import unsupported_numbers
from supsci.domain.eligibility import ELIGIBILITY_VERSION, assess_finding
from supsci.domain.outcomes import (
    ONTOLOGY_VERSION,
    claim_families,
    claims_harm,
    outcome_query,
)
from supsci.domain.verdict import VERDICT_TABLE, Verdict, article_roles, combine, decide
from supsci.llm.ollama import chat
from supsci.retrieval.search import search

RETRIEVAL = os.environ.get("SUPSCI_RETRIEVAL", "v2")
# Atomic claims: judge each claimed outcome separately, then combine (verdict.combine).
ATOMIC = os.environ.get("SUPSCI_ATOMIC", "0") == "1"

# Section priority (retrieval v2): results and conclusions state findings; introductions and
# background mostly restate other studies or hypotheses, so they come last.
_SECTION_ORDER = (
    (re.compile(r"abstract", re.I), 0),
    (re.compile(r"result|finding|conclu|summary", re.I), 1),
    (re.compile(r"discussion|table", re.I), 2),
    (re.compile(r"method|material|design|participant", re.I), 3),
    (re.compile(r"intro|background|rationale", re.I), 5),
)


def _section_rank(kind: str, section: str) -> int:
    if kind == "abstract":
        return 0
    for pattern, rank in _SECTION_ORDER:
        if pattern.search(section or ""):
            return rank
    return 4


def _query_plan(
    support_q: str,
    counter_q: str,
    ingredient: str,
    claimed: set[str],
    form: str | None,
    form_claim: bool,
) -> list[tuple[str, str, int]]:
    """(name, query, passages) per search. v1: claim wording plus its opposite, 5 each. v2 adds
    an outcome-neutral query from the ontology and, for a claim that one form beats another, a
    head-to-head query, keeping about the same 10 passages (so no extra model calls)."""
    if RETRIEVAL == "v1":
        return [("support", support_q, PER_QUERY), ("counter", counter_q, PER_QUERY)]
    neutral = f"{ingredient} supplementation {outcome_query(claimed)}".strip()
    if form_claim:
        named = (
            f"{ingredient} {form}"
            if form and form != "monohydrate"
            else "alternative forms of creatine"
        )
        head = (
            f"{named} versus creatine monohydrate comparison muscle creatine content "
            "buffered hydrochloride ethyl ester"
        )
        return [
            ("form", head, 4),
            ("neutral", neutral, 2),
            ("support", support_q, 2),
            ("counter", counter_q, 2),
        ]
    return [("neutral", neutral, 4), ("support", support_q, 3), ("counter", counter_q, 3)]


POOLED = re.compile(r"meta-analy|systematic review|pooled analysis", re.I)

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
    codes: list[str] = field(default_factory=lambda: list[str]())
    parts: list[dict[str, Any]] = field(default_factory=lambda: list[dict[str, Any]]())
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


LABEL_NAMES = text(
    "SELECT lower(ingredient_name) FROM core.label_ingredient WHERE label_version_id = :lv"
)


GENERIC_WORDS = {"blend", "complex", "matrix", "proprietary", "system", "formula", "extract"}


def _words(name: str) -> set[str]:
    return {w for w in re.findall(r"[a-z]+", name.lower()) if len(w) > 3} - GENERIC_WORDS


def _on_label(conn: Connection, label: dict[str, Any], ingredients: list[str]) -> bool:
    """Does any claimed ingredient share a distinctive word with an ingredient on the label?"""
    names = [r[0] for r in conn.execute(LABEL_NAMES, {"lv": label["label_version_id"]})]
    label_words = set().union(*(_words(n) for n in names if n)) if names else set[str]()
    return any(_words(i) & label_words for i in ingredients)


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
    assessable = bool(ingredients) and bool(claim.get("effects"))
    # Only ingredients in the registry have screened studies; searching the whole library for
    # another one finds papers about something else (a digestive-enzyme claim met protein papers).
    library_key = next((k for k in map(_ingredient_key, ingredients) if k), None)
    if library_key is None and label and not _on_label(conn, label, ingredients):
        # "Delicious chew supports muscle energy": the model named "muscle energy", which is no
        # ingredient on the label; the label says what the product contains. A real ingredient
        # outside the library ("Digestive Enzyme Blend", printed on the label) stays uncovered.
        ingredients, library_key = ["creatine"], "creatine"
    covered = library_key is not None

    claimed = claim_families(claim.get("effects") or [])
    claim_form = normalize_form(claim.get("form"))
    product_form = normalize_form((label or {}).get("creatine_form"))
    is_creatine = library_key == "creatine"
    outcome_names = [e.get("outcome") or "" for e in claim.get("effects") or []]
    form_claim = is_creatine and is_form_claim(
        claim_text, claim_form, product_form, outcome_names, claim.get("comparator")
    )
    effects_ = claim.get("effects") or []
    claims_no_difference = bool(effects_) and all(
        e.get("direction") == "no_difference" for e in effects_
    )
    passages: list[dict[str, Any]] = []
    if assessable and covered:
        support_q, counter_q = _queries(claim, claim_text, ingredients[0])
        plan = _query_plan(
            support_q, counter_q, ingredients[0], claimed, claim_form or product_form, form_claim
        )
        outcomes = [
            (e.get("measure") or e.get("outcome") or "").replace("_", " ")
            for e in claim.get("effects") or []
        ]
        seen: set[int] = set()
        for name, q, n in plan:
            taken = 0
            hits = search(conn, q, k=2 * n + len(seen), ingredient=library_key)
            if RETRIEVAL == "v2":
                hits = sorted(hits, key=lambda h: _section_rank(h.kind, h.section_path))
            for hit in hits:
                if hit.chunk_id in seen or taken >= n:
                    continue
                taken += 1
                seen.add(hit.chunk_id)
                tagged_human = not ({"animal", "in_vitro"} & set(hit.tags))
                lab = label_passage(
                    claim_text,
                    hit.text,
                    model=model,
                    num_gpu=num_gpu,
                    outcomes=outcomes,
                    ingredient=ingredients[0],
                )
                passages.append(
                    {
                        "chunk_id": hit.chunk_id,
                        "pmcid": hit.pmcid,
                        "title": hit.title,
                        "year": hit.pub_year,
                        "section": hit.section_path,
                        "query": name,
                        **lab,
                        "human": tagged_human and lab["population"] in ("human", "unclear"),
                        "review": "review" in hit.tags,
                    }
                )

    # Eligibility gate: each extracted finding is checked against the claim (outcome family,
    # intervention, comparator, result type); only eligible findings count, one role per paper.
    harm_claim = claims_harm(claim.get("effects") or [])
    for p in passages:
        p["pooled"] = bool(POOLED.search(p.get("title") or ""))
        ev = assess_finding(
            p.get("finding"),
            p.get("quote") or "",
            human=p["human"],
            pooled=p["pooled"],
            claimed=claimed,
            claims_no_difference=claims_no_difference,
            claims_harm=harm_claim,
            form_claim=form_claim,
            claim_form=claim_form or product_form,
        )
        p["role"], p["reason"], p["families"] = ev.role, ev.reason, sorted(ev.families)
        p["counted"] = ev.role in ("supports", "contradicts")
        if p["stance"] in ("supports", "contradicts"):
            p["stance"] = ev.role if p["counted"] else "neutral"
    roles = article_roles([(p["pmcid"], p["role"]) for p in passages if p["counted"]])
    indirect = len(
        {p["pmcid"] for p in passages if not p["human"] and p.get("finding") is not None}
    )
    supporting_texts = [p["quote"] for p in passages if p["stance"] == "supports" and p["quote_ok"]]
    # Product-label conditions (the claim itself is general): only for creatine claims.
    issues = (
        [
            i
            for i in (
                dose_issue(_as_float((label or {}).get("creatine_mg"))),
                form_issue(
                    f"creatine {product_form}"
                    if product_form not in (None, "monohydrate")
                    else None,
                    supporting_texts,
                ),
            )
            if i
        ]
        if is_creatine
        else []
    )
    claim_codes = claim_specifics(claim, claim_text) if is_creatine and not form_claim else []
    pooled = frozenset(p["pmcid"] for p in passages if p["pooled"])
    v = decide(
        assessable,
        roles,
        issues,
        covered=covered or not assessable,
        reviews=pooled,
        claim_codes=claim_codes,
        form_claim=form_claim,
        indirect=indirect,
    )
    parts: list[dict[str, Any]] = []
    effects_all = claim.get("effects") or []
    groups = {frozenset(claim_families([e])): e for e in effects_all}
    if ATOMIC and assessable and covered and not form_claim and len(groups) >= 2:
        part_verdicts: list[Verdict] = []
        for fams, e in groups.items():
            part_roles = article_roles(
                [
                    (p["pmcid"], ev.role)
                    for p in passages
                    for ev in [
                        assess_finding(
                            p.get("finding"),
                            p.get("quote") or "",
                            human=p["human"],
                            pooled=p["pooled"],
                            claimed=set(fams),
                            claims_no_difference=e.get("direction") == "no_difference",
                            claims_harm=claims_harm([e]),
                        )
                    ]
                    if ev.role in ("supports", "contradicts")
                ]
            )
            pv = decide(True, part_roles, issues, reviews=pooled, claim_codes=claim_codes)
            part_verdicts.append(pv)
            parts.append(
                {
                    "outcome": (e.get("measure") or e.get("outcome") or "").replace("_", " "),
                    "families": sorted(fams),
                    "verdict": pv.label,
                    "rule": pv.rule,
                    "supporting": pv.supporting,
                    "contradicting": pv.contradicting,
                }
            )
        label_, rule_, reason_ = combine(part_verdicts)
        codes_ = sorted({c for pv in part_verdicts for c in pv.codes})
        v = Verdict(
            label_, rule_, reason_, v.supporting, v.contradicting, v.indirect, v.issues, codes_
        )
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
        codes=v.codes,
        parts=parts,
        passages=passages,
        versions={
            "extractor": extractor,
            "model": model,
            "stance": STANCE_VERSION,
            "eligibility": ELIGIBILITY_VERSION,
            "ontology": ONTOLOGY_VERSION,
            "verdict_table": VERDICT_TABLE,
            "retrieval": RETRIEVAL,
            "atomic": "on" if ATOMIC else "off",
        },
    )
    if explain:
        a.explanation, a.explanation_checked = _explain(a, model, num_gpu)
    return a
