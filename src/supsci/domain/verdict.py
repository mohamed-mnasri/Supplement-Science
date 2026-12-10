"""Verdict decision table v4 (ADR-014: the LLM labels passages, this code picks the verdict).

Input is counted per article, not per passage, so one long paper cannot outvote three short ones.
Only human studies count towards the verdict; animal and in vitro studies are reported as
indirect evidence. Rules are tried in order and the first that matches decides; its id goes into
the rule trace shown with every verdict.

Reviews and meta-analyses count twice (they summarise many trials); single trials count once.
Passages found only by the counter query count when they come from a review (pipeline).

| Rule | When (s, c = weighted supporting / contradicting human articles) | Verdict |
| --- | --- | --- |
| V0 | the claim has no ingredient or no effect to check | Unable to assess |
| V0b | the claimed ingredient has no studies in the library | Insufficient evidence |
| V1 | s + c = 0 | Insufficient evidence |
| V2 | s >= 2 and s >= 1.5c, applicability issues found | Conditional support |
| V3 | s >= 2 and s >= 1.5c | Supported |
| V4 | c >= 2 and c >= 1.5s | Contradicted |
| V5 | s >= 1, c >= 1 and s + c >= 3 | Mixed |
| V6 | anything else (one or two studies, not clear) | Insufficient evidence |
"""

from collections import Counter
from dataclasses import dataclass, field

SUPPORTED = "Supported"
CONDITIONAL = "Conditional support"
MIXED = "Mixed"
CONTRADICTED = "Contradicted"
INSUFFICIENT = "Insufficient evidence"
UNABLE = "Unable to assess"

STANCES = ("supports", "contradicts", "neutral", "not_relevant")


@dataclass(frozen=True)
class Verdict:
    label: str
    rule: str
    reason: str
    supporting: int
    contradicting: int
    indirect: int
    issues: list[str] = field(default_factory=lambda: list[str]())


def article_stances(passages: list[tuple[str, str, bool]]) -> dict[str, tuple[str, bool]]:
    """(article id, stance, is_human) per passage -> one (stance, is_human) per article.

    An article's stance is its most frequent supports/contradicts label; a tie between the two,
    or only neutral passages, makes it neutral.
    """
    by_article: dict[str, list[str]] = {}
    human: dict[str, bool] = {}
    for article, stance, is_human in passages:
        by_article.setdefault(article, []).append(stance)
        human[article] = human.get(article, False) or is_human
    result: dict[str, tuple[str, bool]] = {}
    for article, stances in by_article.items():
        counts = Counter(s for s in stances if s in ("supports", "contradicts"))
        if counts["supports"] > counts["contradicts"]:
            result[article] = ("supports", human[article])
        elif counts["contradicts"] > counts["supports"]:
            result[article] = ("contradicts", human[article])
        else:
            result[article] = ("neutral", human[article])
    return result


MAJORITY = 1.5
REVIEW_WEIGHT = 2


def decide(
    assessable: bool,
    articles: dict[str, tuple[str, bool]],
    issues: list[str],
    covered: bool = True,
    reviews: frozenset[str] = frozenset(),
) -> Verdict:
    def weight(article: str) -> int:
        return REVIEW_WEIGHT if article in reviews else 1

    s = sum(weight(a) for a, (st, human) in articles.items() if human and st == "supports")
    c = sum(weight(a) for a, (st, human) in articles.items() if human and st == "contradicts")
    indirect = sum(1 for stance, human in articles.values() if not human and stance != "neutral")

    def verdict(label: str, rule: str, reason: str, with_issues: bool = False) -> Verdict:
        return Verdict(label, rule, reason, s, c, indirect, issues if with_issues else [])

    if not assessable:
        return verdict(UNABLE, "V0", "the claim names no ingredient or no effect to check")
    if not covered:
        return verdict(
            INSUFFICIENT, "V0b", "the research library has no studies of this ingredient"
        )
    if s + c == 0:
        return verdict(INSUFFICIENT, "V1", "no human study found that addresses the claim")
    if s >= 2 and s >= MAJORITY * c:
        if issues:
            return verdict(
                CONDITIONAL,
                "V2",
                "human studies support it, but not under this product's conditions",
                with_issues=True,
            )
        return verdict(SUPPORTED, "V3", "most human studies found support the claim")
    if c >= 2 and c >= MAJORITY * s:
        return verdict(CONTRADICTED, "V4", "most human studies found contradict the claim")
    if s >= 1 and c >= 1 and s + c >= 3:
        return verdict(MIXED, "V5", "human studies disagree")
    return verdict(INSUFFICIENT, "V6", "too few human studies to decide")
