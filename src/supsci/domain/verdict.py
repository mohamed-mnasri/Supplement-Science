"""Verdict decision table v5 (ADR-014: the LLM extracts findings, this code picks the verdict).

Input is one role per article (`article_roles`), built only from findings that passed the
eligibility gate (`domain.eligibility`): a paper counts once however many passages it has, and
which search query found it does not matter. Meta-analyses and systematic reviews count twice;
narrative reviews and single trials count once. A single null trial is inconclusive, not
contradicting (it is shown but not counted). Rules are tried in order; the first match decides
and its id goes into the rule trace shown with every verdict.

| Rule | When (s, c = weighted supporting / contradicting human articles) | Verdict |
| --- | --- | --- |
| V0 | the claim has no ingredient or no effect to check | Unable to assess |
| V0b | the claimed ingredient has no studies in the library | Insufficient evidence |
| VF1 | claim of one form beating another, no head-to-head study found | Insufficient evidence |
| VF2 | claim of one form beating another, head-to-head studies mostly favour it | Supported |
| VF3 | claim of one form beating another, head-to-head studies find it no better | Contradicted |
| V1 | s + c = 0 | Insufficient evidence |
| V2b | s >= 2, s >= 1.5c, claim states an unestablished form, dose or number | Insufficient |
| V2 | s >= 2, s >= 1.5c, product dose or form differs from the studies | Conditional |
| V3 | s >= 2 and s >= 1.5c | Supported |
| V4 | c >= 2 and c >= 1.5s | Contradicted |
| V5 | s >= 1, c >= 1 and s + c >= 3 | Mixed |
| V6 | anything else (one or two studies, not clear) | Insufficient evidence |
"""

from collections import Counter
from dataclasses import dataclass, field

VERDICT_TABLE = "v5"

SUPPORTED = "Supported"
CONDITIONAL = "Conditional support"
MIXED = "Mixed"
CONTRADICTED = "Contradicted"
INSUFFICIENT = "Insufficient evidence"
UNABLE = "Unable to assess"

STANCES = ("supports", "contradicts", "neutral", "not_relevant")

MAJORITY = 1.5
POOLED_WEIGHT = 2  # meta-analysis or systematic review


@dataclass(frozen=True)
class Verdict:
    label: str
    rule: str
    reason: str
    supporting: int
    contradicting: int
    indirect: int
    issues: list[str] = field(default_factory=lambda: list[str]())
    codes: list[str] = field(default_factory=lambda: list[str]())


def article_roles(evidence: list[tuple[str, str]]) -> dict[str, str]:
    """(article id, role) per counted finding -> one role per article.

    The article's role is its more frequent of supports/contradicts; a tie, or only
    inconclusive findings, makes it inconclusive.
    """
    by_article: dict[str, Counter[str]] = {}
    for article, role in evidence:
        by_article.setdefault(article, Counter())[role] += 1
    result: dict[str, str] = {}
    for article, counts in by_article.items():
        if counts["supports"] > counts["contradicts"]:
            result[article] = "supports"
        elif counts["contradicts"] > counts["supports"]:
            result[article] = "contradicts"
        else:
            result[article] = "inconclusive"
    return result


POSITIVE = (SUPPORTED, CONDITIONAL)


def combine(parts: list[Verdict]) -> tuple[str, str, str]:
    """Verdicts of the separate outcomes of one compound claim -> (label, rule, reason).

    "Strength, endurance, recovery, no side effects" is several claims. If some parts hold and
    others do not, the compound claim is Mixed (partly supported): a supported part cannot hide
    an unsupported or contradicted one (such as a safety promise).
    """
    labels = {p.label for p in parts}
    if len(labels) == 1:
        return parts[0].label, "VA1", "every part of the claim got the same verdict"
    if labels <= set(POSITIVE):
        return CONDITIONAL, "VA3", "every part has support, some only under conditions"
    if labels & set(POSITIVE):
        return MIXED, "VA2", "some parts of the claim are supported and others are not"
    if CONTRADICTED in labels:
        return CONTRADICTED, "VA4", "no part is supported and some are contradicted"
    if MIXED in labels:
        return MIXED, "VA5", "no part is supported; the evidence on some parts disagrees"
    return INSUFFICIENT, "VA6", "no part of the claim has enough evidence"


def article_stances(passages: list[tuple[str, str, bool]]) -> dict[str, tuple[str, bool]]:
    """(article id, stance, is_human) per passage -> one (stance, is_human) per article (v4 API)."""
    by_article: dict[str, list[str]] = {}
    human: dict[str, bool] = {}
    for article, stance, is_human in passages:
        by_article.setdefault(article, []).append(stance)
        human[article] = human.get(article, False) or is_human
    roles = article_roles(
        [(a, s) for a, stances in by_article.items() for s in stances if s in STANCES[:2]]
    )
    return {
        a: (roles.get(a, "inconclusive").replace("inconclusive", "neutral"), human[a])
        for a in by_article
    }


def decide(
    assessable: bool,
    articles: dict[str, tuple[str, bool]] | dict[str, str],
    issues: list[str],
    covered: bool = True,
    reviews: frozenset[str] = frozenset(),
    *,
    claim_codes: list[str] | None = None,
    form_claim: bool = False,
    indirect: int = 0,
) -> Verdict:
    """`articles` maps article id -> role (or the v4 (stance, is_human) pair); `reviews` holds
    the pooled analyses (meta-analyses, systematic reviews), which count twice."""
    roles: dict[str, str] = {}
    for a, value in articles.items():
        if isinstance(value, tuple):
            stance, human = value
            if human:
                roles[a] = stance
            elif stance != "neutral":
                indirect += 1
        else:
            roles[a] = value

    def weight(article: str) -> int:
        return POOLED_WEIGHT if article in reviews else 1

    s = sum(weight(a) for a, r in roles.items() if r == "supports")
    c = sum(weight(a) for a, r in roles.items() if r == "contradicts")
    codes = list(claim_codes or [])

    def verdict(
        label: str,
        rule: str,
        reason: str,
        with_issues: bool = False,
        extra: list[str] | None = None,
    ) -> Verdict:
        return Verdict(
            label,
            rule,
            reason,
            s,
            c,
            indirect,
            issues if with_issues else [],
            codes + (extra or []),
        )

    if not assessable:
        return verdict(UNABLE, "V0", "the claim names no ingredient or no effect to check")
    if not covered:
        return verdict(
            INSUFFICIENT, "V0b", "the research library has no studies of this ingredient"
        )
    if form_claim:
        if s + c == 0:
            return verdict(
                INSUFFICIENT,
                "VF1",
                "no study found that compares this form with creatine monohydrate",
                extra=["FORM_NOT_ESTABLISHED"],
            )
        if s > c:
            return verdict(SUPPORTED, "VF2", "head-to-head studies favour this form")
        return verdict(
            CONTRADICTED,
            "VF3",
            "head-to-head studies found this form no better than creatine monohydrate",
            extra=["DIRECT_CONTRARY_EVIDENCE"],
        )
    if s + c == 0:
        return verdict(INSUFFICIENT, "V1", "no conclusive human study found for this outcome")
    if s >= 2 and s >= MAJORITY * c:
        if codes:
            return verdict(
                INSUFFICIENT,
                "V2b",
                "the general effect has support, but not the form, dose or amount the claim states",
            )
        if issues:
            return verdict(
                CONDITIONAL,
                "V2",
                "human studies support it, but not under this product's conditions",
                with_issues=True,
            )
        return verdict(SUPPORTED, "V3", "most human studies found support the claim")
    if c >= 2 and c >= MAJORITY * s:
        return verdict(
            CONTRADICTED,
            "V4",
            "most human studies found contradict the claim",
            extra=["DIRECT_CONTRARY_EVIDENCE"],
        )
    if s >= 1 and c >= 1 and s + c >= 3:
        return verdict(MIXED, "V5", "human studies disagree")
    return verdict(INSUFFICIENT, "V6", "too few conclusive human studies to decide")
