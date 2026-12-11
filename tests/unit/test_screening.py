from supsci.domain.screening import screen_rules


def test_corrections_are_excluded() -> None:
    r = screen_rules("Correction: creatine and strength", "text", "correction")
    assert r.decision == "exclude"


def test_creatine_kinase_only_is_excluded() -> None:
    r = screen_rules(
        "Marathon running raises creatine kinase",
        "Serum CK rose after the race.",
        "research-article",
    )
    assert r.decision == "exclude" and "marker" in (r.reason or "")


def test_supplementation_with_ck_outcome_goes_to_llm() -> None:
    r = screen_rules(
        "Creatine supplementation and muscle damage",
        "Creatine monohydrate supplementation reduced creatine kinase after exercise.",
        "research-article",
    )
    assert r.decision == "llm_check"


def test_tags_animal_trial_and_missing_abstract() -> None:
    r = screen_rules(
        "Creatine supplementation in mice: a randomized study", None, "research-article"
    )
    assert r.decision == "llm_check"
    assert {"animal", "trial", "no_abstract"} <= set(r.tags)


def test_creatine_trial_measuring_ck_is_not_a_marker_article() -> None:
    # M6: the ethyl ester and buffered head-to-head trials measure creatine kinase too; the old
    # rule excluded them as "creatine only as a lab marker".
    for title in (
        "The effects of creatine ethyl ester supplementation combined with heavy resistance "
        "training on body composition and serum creatinine",
        "A buffered form of creatine does not promote greater changes in muscle creatine content",
    ):
        assert screen_rules(title, "Serum creatinine and CK were measured.", None).decision == (
            "llm_check"
        )
    assert screen_rules("Serum creatinine in kidney disease", None, None).decision == "exclude"
