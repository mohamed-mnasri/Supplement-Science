from supsci.llm.bench import score_fields, text_match


def gold(**kw):
    base = {
        "ingredients": None,
        "form": None,
        "dose_amount": None,
        "dose_unit": None,
        "frequency": None,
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


def test_mass_doses_compared_in_mg() -> None:
    s = score_fields(gold(dose_amount=5.25, dose_unit="g"), gold(dose_amount=5250, dose_unit="mg"))
    assert (s["dose_amount"].tp, s["dose_unit"].tp) == (1, 1)
    wrong = score_fields(gold(dose_amount=3, dose_unit="g"), gold(dose_amount=5, dose_unit="g"))
    assert (wrong["dose_amount"].fp, wrong["dose_unit"].tp) == (1, 1)


def test_serving_units_must_match() -> None:
    s = score_fields(
        gold(dose_amount=2, dose_unit="capsule"), gold(dose_amount=2, dose_unit="tablet")
    )
    assert (s["dose_amount"].tp, s["dose_unit"].fp) == (1, 1)


def test_frequency_scored_as_text() -> None:
    s = score_fields(gold(frequency="daily"), gold(frequency="daily"))
    assert s["frequency"].tp == 1
    assert score_fields(gold(), gold(frequency="daily"))["frequency"].fn == 1
