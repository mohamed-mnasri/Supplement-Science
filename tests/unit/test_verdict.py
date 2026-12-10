from supsci.domain.applicability import dose_issue, form_issue
from supsci.domain.checks import quote_found, unsupported_numbers
from supsci.domain.verdict import article_stances, decide


def arts(*items: tuple[str, bool]) -> dict[str, tuple[str, bool]]:
    return {f"PMC{i}": item for i, item in enumerate(items)}


S, C, N = ("supports", True), ("contradicts", True), ("neutral", True)


def test_decision_table() -> None:
    assert decide(False, arts(S, S), []).rule == "V0"
    assert decide(True, {}, []).label == "Insufficient evidence"
    assert decide(True, arts(S, S, C), []).label == "Supported"
    assert decide(True, arts(S, S), ["dose"]).label == "Conditional support"
    assert decide(True, arts(C, C, S), []).label == "Contradicted"
    assert decide(True, arts(S, S, C, C), []).label == "Mixed"
    assert decide(True, arts(S, N), []).rule == "V6"  # one study is not enough


def test_only_human_studies_count() -> None:
    v = decide(True, arts(("supports", False), ("supports", False)), [])
    assert v.rule == "V1" and v.indirect == 2


def test_article_stance_is_majority_of_its_passages() -> None:
    res = article_stances(
        [
            ("A", "supports", True),
            ("A", "supports", True),
            ("A", "contradicts", True),
            ("B", "supports", False),
            ("B", "contradicts", False),
        ]
    )
    assert res == {"A": ("supports", True), "B": ("neutral", False)}


def test_applicability_rules() -> None:
    assert dose_issue(750) is not None and dose_issue(5000) is None and dose_issue(None) is None
    assert form_issue("creatine hcl", ["creatine monohydrate improved strength"]) is not None
    assert form_issue("creatine hcl", ["creatine HCl at 1.5 g"]) is None
    assert form_issue("creatine monohydrate", []) is None


def test_quote_and_number_checks() -> None:
    passage = "Creatine  improved bench press 1RM by 6.85 kg compared with placebo."
    assert quote_found("creatine improved bench press 1RM", passage)
    assert not quote_found("creatine doubled bench press strength", passage)
    assert not quote_found("improved", passage)  # too short to count as evidence
    assert unsupported_numbers("Gains of 6.85 kg in 3 studies.", [passage, "3"]) == set()
    assert unsupported_numbers("A 40% gain.", [passage]) == {"40"}


def test_ingredient_outside_library_is_insufficient() -> None:
    articles = {"a": ("contradicts", True), "b": ("contradicts", True)}
    v = decide(True, articles, [], covered=False)
    assert (v.label, v.rule) == ("Insufficient evidence", "V0b")


def test_no_difference_claim_searches_for_an_effect() -> None:
    from supsci.assess.pipeline import _queries  # pyright: ignore[reportPrivateUsage]

    claim = {"effects": [{"outcome": "strength", "measure": None, "direction": "no_difference"}]}
    _, counter = _queries(claim, "equal gains", "creatine")
    assert counter == "creatine supplementation improved strength"


def test_reviews_count_twice() -> None:
    articles = {
        "r1": ("supports", True),
        "t1": ("supports", True),
        "t2": ("contradicts", True),
        "t3": ("contradicts", True),
    }
    assert decide(True, articles, []).label == "Mixed"  # 2 vs 2
    v = decide(True, articles, [], reviews=frozenset({"r1"}))
    assert (v.label, v.supporting, v.contradicting) == ("Supported", 3, 2)
