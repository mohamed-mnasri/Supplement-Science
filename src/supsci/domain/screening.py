"""Screening rules for research articles (architecture 5.1). Pure functions, no I/O.

Rules only exclude on clear evidence (wrong article type, creatine only as a blood marker).
Animal and in-vitro studies are kept but tagged, so they can count as indirect evidence later.
Everything a rule does not exclude goes to the LLM relevance check.
"""

import re
from dataclasses import dataclass, field

EXCLUDED_TYPES = {
    "correction",
    "retraction",
    "expression-of-concern",
    "erratum",
    "editorial",
    "letter",
    "reply",
    "news",
    "obituary",
    "book-review",
}

TAGS = {
    "animal": r"\b(rats?|mice|mouse|murine|rodents?|piglets?|pigs|broilers?|chickens?|dogs?|"
    r"horses?|cattle|zebrafish|drosophila|c\. elegans)\b",
    "in_vitro": r"\b(in vitro|cell line|cultured cells|myotubes|c2c12)\b",
    "review": r"\b(systematic review|meta-analys[ie]s|narrative review|scoping review|"
    r"umbrella review)\b",
    "trial": r"\b(randomi[sz]ed|placebo|double-blind|crossover|controlled trial)\b",
}
_TAG_RES = {k: re.compile(v, re.IGNORECASE) for k, v in TAGS.items()}
_SUPPLEMENT = re.compile(r"creatine\s+(monohydrate\s+)?(supplement|loading|intake|ingestion)", re.I)
_MARKER = re.compile(r"creatine\s+(kinase|phosphokinase)|serum creatinine|\bCK\b", re.I)


@dataclass
class RuleResult:
    decision: str  # "exclude" or "llm_check"
    reason: str | None = None
    tags: list[str] = field(default_factory=lambda: list[str]())


def screen_rules(title: str, abstract: str | None, article_type: str | None) -> RuleResult:
    text = f"{title} {abstract or ''}"
    tags = sorted(k for k, rx in _TAG_RES.items() if rx.search(text))
    if (article_type or "").lower() in EXCLUDED_TYPES:
        return RuleResult("exclude", f"article type: {article_type}", tags)
    if not abstract:
        tags.append("no_abstract")
    if _MARKER.search(text) and not _SUPPLEMENT.search(text):
        return RuleResult("exclude", "creatine only as a blood marker (kinase/creatinine)", tags)
    return RuleResult("llm_check", None, tags)
