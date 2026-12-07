from supsci.llm.bench import score_fields, text_match


def gold(**kw):
    base = {
        "ingredients": None,
        "form": None,
        "dose_amount": None,
        "dose_unit": None,
        "duration_weeks": None,
        "population": None,
        "effects": [],
        "comparator": None,
        "effect_size": None,
        "study_cited": False,
    }
    return base | kw


def eff(outcome, measure=None, direction=None):
    return {"outcome": outcome, "measure": measure, "direction": direction}


def test_perfect_answer_has_no_errors() -> None:
    g = gold(
        ingredients=["creatine"],
        dose_amount=2,
        dose_unit="tablet",
        effects=[eff("strength", "bench press", "increase")],
    )
    counts = score_fields(g, g)
    assert all(c.fp == 0 and c.fn == 0 for c in counts.values())


def test_invented_population_is_a_false_positive() -> None:
    counts = score_fields(gold(population="athletes"), gold())
    assert (counts["population"].fp, counts["population"].fn) == (1, 0)


def test_missed_dose_is_a_false_negative() -> None:
    counts = score_fields(gold(), gold(dose_amount=5))
    assert (counts["dose_amount"].fp, counts["dose_amount"].fn) == (0, 1)


def test_each_effect_keeps_its_own_direction() -> None:
    g = gold(
        effects=[eff("strength", None, "increase"), eff("side_effects", None, "no_difference")]
    )
    p = gold(effects=[eff("strength", None, "increase"), eff("side_effects", None, "increase")])
    counts = score_fields(p, g)
    assert (counts["outcomes"].tp, counts["outcomes"].fp, counts["outcomes"].fn) == (2, 0, 0)
    d = counts["effect_directions"]
    assert (d.tp, d.fp, d.fn) == (1, 1, 1)


def test_measures_must_match_outcome_and_wording() -> None:
    g = gold(effects=[eff("strength", "bench press"), eff("power", "vertical jump")])
    p = gold(effects=[eff("strength", "bench press performance"), eff("power", "sprint")])
    m = score_fields(p, g)["measures"]
    assert (m.tp, m.fp, m.fn) == (1, 1, 1)


def test_text_match_tolerates_wording() -> None:
    assert text_match("healthy, young adults", "healthy young adults")
    assert not text_match("older adults", "female soccer players")
