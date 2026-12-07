from supsci.llm.bench import score_fields, text_match


def gold(**kw):
    base = {
        "ingredients": None,
        "form": None,
        "dose_amount": None,
        "dose_unit": None,
        "duration_weeks": None,
        "population": None,
        "outcomes": [],
        "comparator": None,
        "direction": None,
        "effect_size": None,
        "study_cited": False,
    }
    return base | kw


def test_perfect_answer_has_no_errors() -> None:
    g = gold(ingredients=["creatine"], dose_amount=5, dose_unit="g", outcomes=["strength"])
    counts = score_fields(g, g)
    assert all(c.fp == 0 and c.fn == 0 for c in counts.values())


def test_invented_population_is_a_false_positive() -> None:
    counts = score_fields(gold(population="athletes"), gold())
    assert (counts["population"].fp, counts["population"].fn) == (1, 0)


def test_missed_dose_is_a_false_negative() -> None:
    counts = score_fields(gold(), gold(dose_amount=5))
    assert (counts["dose_amount"].fp, counts["dose_amount"].fn) == (0, 1)


def test_wrong_value_counts_as_both() -> None:
    counts = score_fields(gold(direction="support"), gold(direction="increase"))
    assert (counts["direction"].fp, counts["direction"].fn) == (1, 1)


def test_outcomes_scored_per_item() -> None:
    counts = score_fields(
        gold(outcomes=["strength", "energy"]), gold(outcomes=["strength", "power"])
    )
    c = counts["outcomes"]
    assert (c.tp, c.fp, c.fn) == (1, 1, 1)


def test_text_match_tolerates_wording() -> None:
    assert text_match("healthy, young adults", "healthy young adults")
    assert not text_match("older adults", "female soccer players")
