"""Evidence eligibility gate: may this finding count towards the verdict, and which way?

PICO-style checks in code on the fields the model extracted (`assess.stance.extract_finding`):
population (human), intervention (the supplement itself, not a mix, another substance or
stopping it), comparator (a between-group result, not a within-group change), and outcome
(the claimed outcome family, from the ontology). A finding that fails a check is kept for
display with a reason code but does not count. Rules, not the LLM.

Result interpretation (absence of evidence is not evidence of absence):
- benefit -> supports; harm -> contradicts (flipped for a claim that says "no difference").
- no_difference from a meta-analysis or a sentence summing up many studies -> contradicts.
- no_difference from a single trial -> inconclusive: one null trial rarely rules an effect out.
- within-group change only, or an unclear result -> does not count.
"""

from dataclasses import dataclass
from typing import Any

from supsci.domain.applicability import names_form
from supsci.domain.outcomes import families_in, matches

ELIGIBILITY_VERSION = "eligibility-v2"

SUPPORTS = "supports"
CONTRADICTS = "contradicts"
INCONCLUSIVE = "inconclusive"
INELIGIBLE = "ineligible"

# Reason codes
NO_FINDING = "NO_FINDING"
NOT_HUMAN = "INSUFFICIENT_HUMAN_EVIDENCE"
NO_MATCHING_OUTCOME = "NO_MATCHING_OUTCOME"
INTERVENTION_MISMATCH = "INTERVENTION_MISMATCH"
CESSATION = "CESSATION_NOT_SUPPLEMENTATION"
COMPARATOR_MISMATCH = "COMPARATOR_MISMATCH"
BETWEEN_GROUP_UNCLEAR = "BETWEEN_GROUP_EFFECT_UNCLEAR"
UNCLEAR_RESULT = "UNCLEAR_RESULT"
INCONCLUSIVE_RESULT = "INCONCLUSIVE_RESULT"
FORM_COMPARISON = "FORM_COMPARISON"
FORM_NOT_NAMED = "FORM_NOT_NAMED"


@dataclass(frozen=True)
class Evidence:
    role: str  # supports, contradicts, inconclusive, ineligible
    reason: str | None
    families: frozenset[str]


def assess_finding(
    finding: dict[str, Any] | None,
    quote: str,
    *,
    human: bool,
    pooled: bool,
    claimed: set[str],
    claims_no_difference: bool = False,
    claims_harm: bool = False,
    form_claim: bool = False,
    claim_form: str | None = None,
) -> Evidence:
    """One extracted finding against one claim -> its role in the verdict, with a reason code.

    `pooled`: the paper is a meta-analysis or systematic review. A finding the model marks as a
    summary of many studies is treated the same way for null results.
    """
    if not finding:
        return Evidence(INELIGIBLE, NO_FINDING, frozenset())
    fams = families_in(finding.get("outcome")) or families_in(quote)
    fs = frozenset(fams)
    intervention = finding.get("intervention")
    result = finding.get("result")
    summary = pooled or finding.get("scope") == "summary"
    if not human:
        return Evidence(INELIGIBLE, NOT_HUMAN, fs)
    if intervention == "stopped":
        return Evidence(INELIGIBLE, CESSATION, fs)
    if intervention in ("other_supplement", "combination", "unclear"):
        return Evidence(INELIGIBLE, INTERVENTION_MISMATCH, fs)
    if intervention == "form_comparison" and not form_claim:
        # Form A versus form B says nothing about creatine versus placebo.
        return Evidence(INELIGIBLE, COMPARATOR_MISMATCH, fs)
    if form_claim:
        # A claim that one form beats another needs a head-to-head study of that same form;
        # a remark about "other forms" in general does not test it.
        if intervention != "form_comparison":
            return Evidence(INELIGIBLE, COMPARATOR_MISMATCH, fs)
        if not names_form(f"{quote} {finding.get('outcome') or ''}", claim_form):
            return Evidence(INELIGIBLE, FORM_NOT_NAMED, fs)
    elif not matches(fams, claimed):
        return Evidence(INELIGIBLE, NO_MATCHING_OUTCOME, fs)
    if result == "within_group_only":
        return Evidence(INELIGIBLE, BETWEEN_GROUP_UNCLEAR, fs)
    if result not in ("benefit", "harm", "no_difference"):
        return Evidence(INELIGIBLE, UNCLEAR_RESULT, fs)

    if form_claim:
        # The claim says the alternative form is better: equal or worse contradicts it.
        return Evidence(SUPPORTS if result == "benefit" else CONTRADICTS, FORM_COMPARISON, fs)
    if claims_no_difference:
        # "No side effects": no difference supports, a harm contradicts.
        return Evidence(CONTRADICTS if result == "harm" else SUPPORTS, None, fs)
    if claims_harm:
        # "Causes cramps": more cramps supports it, fewer contradicts it.
        if result == "harm":
            return Evidence(SUPPORTS, None, fs)
        if result == "benefit" or summary:
            return Evidence(CONTRADICTS, None, fs)
        return Evidence(INCONCLUSIVE, INCONCLUSIVE_RESULT, fs)
    if result == "benefit":
        return Evidence(SUPPORTS, None, fs)
    if result == "harm":
        return Evidence(CONTRADICTS, None, fs)
    if summary:
        return Evidence(CONTRADICTS, None, fs)
    return Evidence(INCONCLUSIVE, INCONCLUSIVE_RESULT, fs)
