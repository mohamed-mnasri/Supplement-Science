"""Eligibility gate, outcome ontology and claim specifics; real failure sentences as fixtures."""

from typing import Any

from supsci.domain.applicability import claim_specifics, is_form_claim, normalize_form
from supsci.domain.eligibility import (
    BETWEEN_GROUP_UNCLEAR,
    CESSATION,
    COMPARATOR_MISMATCH,
    CONTRADICTS,
    FORM_NOT_NAMED,
    INCONCLUSIVE,
    INELIGIBLE,
    INTERVENTION_MISMATCH,
    NO_MATCHING_OUTCOME,
    SUPPORTS,
    Evidence,
    assess_finding,
)
from supsci.domain.outcomes import claim_families, families_in, matches
from supsci.domain.verdict import decide


def check(finding: dict[str, str] | None, claimed: set[str], **kw: Any) -> Evidence:
    return assess_finding(finding, "", human=True, pooled=False, claimed=claimed, **kw)


def f(
    outcome: str,
    intervention: str = "supplement_alone",
    result: str = "benefit",
    scope: str = "single_study",
) -> dict[str, str]:
    return {"outcome": outcome, "intervention": intervention, "result": result, "scope": scope}


def test_ontology_keeps_most_specific_family() -> None:
    assert families_in("maximal aerobic fitness") == {"aerobic_endurance"}
    assert families_in("bench press 1RM") == {"strength"}
    assert families_in("memory performance") == {"cognition"}
    assert families_in("athletic performance") == {"exercise_performance"}
    assert families_in("lean tissue mass") == {"lean_mass"}


def test_claim_families_and_matching() -> None:
    assert claim_families([{"outcome": "power", "measure": None}]) == {"power"}
    assert claim_families([{"outcome": "performance", "measure": "sprint performance"}]) == {
        "sprint_anaerobic"
    }
    assert matches({"lean_mass"}, {"muscle_mass"})  # narrower evidence, broader claim
    assert matches({"strength"}, {"exercise_performance"})
    assert not matches({"aerobic_endurance"}, {"power"})


def test_other_outcome_does_not_count() -> None:
    e = check(f("maximal aerobic fitness", "supplement_alone", "no_difference"), {"power"})
    assert (e.role, e.reason) == (INELIGIBLE, NO_MATCHING_OUTCOME)


def test_combination_cessation_and_other_supplement_do_not_count() -> None:
    assert check(f("aerobic fitness", "combination"), {"power"}).reason == INTERVENTION_MISMATCH
    assert check(f("lean tissue mass", "stopped"), {"muscle_mass"}).reason == CESSATION
    assert check(f("strength", "other_supplement"), {"strength"}).reason == INTERVENTION_MISMATCH


def test_added_to_other_isolates_the_supplement() -> None:
    assert check(f("strength", "added_to_other"), {"strength"}).role == SUPPORTS


def test_within_group_change_is_not_an_effect() -> None:
    e = check(f("repeated-sprint time", result="within_group_only"), {"sprint_anaerobic"})
    assert e.reason == BETWEEN_GROUP_UNCLEAR


def test_single_null_trial_is_inconclusive_but_a_review_contradicts() -> None:
    null = f("muscle strength", result="no_difference")
    assert check(null, {"strength"}).role == INCONCLUSIVE
    pooled = assess_finding(null, "", human=True, pooled=True, claimed={"strength"})
    assert pooled.role == CONTRADICTS
    summary = f("muscle strength", result="no_difference", scope="summary")
    assert check(summary, {"strength"}).role == CONTRADICTS


def test_harm_claim_polarity() -> None:
    fewer = f("muscle cramps")
    assert check(fewer, {"safety"}, claims_harm=True).role == CONTRADICTS
    more = f("muscle cramps", result="harm")
    assert check(more, {"safety"}, claims_harm=True).role == SUPPORTS


def test_no_difference_claim_flips() -> None:
    e = check(f("side effects", result="no_difference"), {"safety"}, claims_no_difference=True)
    assert e.role == SUPPORTS


def test_form_claims_need_head_to_head_studies() -> None:
    general = f("muscle creatine content")
    assert check(general, {"muscle_creatine"}, form_claim=True).reason == COMPARATOR_MISMATCH
    head = f("muscle creatine content", "form_comparison", "no_difference")
    assert check(head, {"muscle_creatine"}, form_claim=True).reason == FORM_NOT_NAMED
    named = f("buffered creatine muscle creatine content", "form_comparison", "no_difference")
    kw = {"form_claim": True, "claim_form": "buffered"}
    assert check(named, {"muscle_creatine"}, **kw).role == CONTRADICTS
    assert check(head, {"strength"}).reason == COMPARATOR_MISMATCH


def test_forms_and_claim_specifics() -> None:
    assert normalize_form("creatine HCl") == "hcl"
    assert normalize_form("Powerful Creatine") is None
    assert is_form_claim("more efficient than ordinary creatine monohydrate", None, None, [], None)
    assert is_form_claim("Increased Bioavailability", None, "buffered", ["absorption"], None)
    assert not is_form_claim("help replenish muscle creatine", None, "hcl", ["absorption"], None)
    claim = {"form": "creatine nitrate", "dose_amount": 750, "dose_unit": "mg"}
    assert claim_specifics(claim, "750 mg creatine nitrate") == [
        "FORM_NOT_ESTABLISHED",
        "DOSE_NOT_ESTABLISHED",
    ]
    assert claim_specifics({}, "increase lean muscle mass by 2.3 kg") == [
        "NUMERIC_CLAIM_UNVERIFIED"
    ]


def test_verdict_v5_rules() -> None:
    support = {"a": "supports", "b": "supports"}
    assert decide(True, support, []).label == "Supported"
    v = decide(True, support, [], claim_codes=["FORM_NOT_ESTABLISHED"])
    assert (v.label, v.rule) == ("Insufficient evidence", "V2b")
    assert decide(True, support, ["form"]).label == "Conditional support"
    assert decide(True, {}, [], form_claim=True).rule == "VF1"
    assert decide(True, {"a": "contradicts"}, [], form_claim=True).label == "Contradicted"
    assert decide(True, {"a": "inconclusive", "b": "inconclusive"}, []).rule == "V1"


def test_compound_claims_combine_parts() -> None:
    from supsci.domain.verdict import Verdict, combine

    def v(label: str) -> Verdict:
        return Verdict(label, "", "", 0, 0, 0)

    assert combine([v("Supported"), v("Supported")])[0] == "Supported"
    assert combine([v("Supported"), v("Insufficient evidence")])[:2] == ("Mixed", "VA2")
    assert combine([v("Supported"), v("Conditional support")])[0] == "Conditional support"
    assert combine([v("Contradicted"), v("Insufficient evidence")])[0] == "Contradicted"
