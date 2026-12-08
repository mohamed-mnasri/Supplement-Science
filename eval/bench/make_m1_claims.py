"""Writes eval/bench/m1_claims.jsonl (schema claim-v2).

Gold answers drafted by Claude. Items Mohamed has checked are marked review_status "reviewed"
(provenance human_reviewed); the rest stay "draft". Development benchmark only, never the
frozen set.

Review history:
- 2026-12-07 Mohamed: item 6 dose is stated as "2 tablets"; item 10 needs the specific measures
  (bench press, vertical jump, 100 yard dash); item 15 "No Side Effects" was not captured;
  item 27 "no bloating" was unclear. Led to claim-v1: one direction per effect, a specific
  measure per effect, and serving units (tablet, capsule, scoop, serving).
- 2026-12-08 Mohamed reviewed the other 26: item 3 "daily regiment" was not captured (no field for
  how often). Led to claim-v2: a frequency field. Measure rule applied (Claude's recommendation,
  Mohamed did not object): a measure must be more specific than the outcome, as the shortest
  phrase naming it (items 4, 5, 20, 24, 25, 26, 30). All 30 items are now reviewed.
"""

import json
from pathlib import Path

N = None
REVIEWED = set(range(1, 31))


def e(outcome, measure=N, direction=N):
    return {"outcome": outcome, "measure": measure, "direction": direction}


def g(
    ingredients=N,
    form=N,
    dose_amount=N,
    dose_unit=N,
    frequency=N,
    duration_weeks=N,
    population=N,
    effects=(),
    comparator=N,
    effect_size=N,
    study_cited=False,
):
    return {
        "ingredients": list(ingredients) if ingredients else None,
        "form": form,
        "dose_amount": dose_amount,
        "dose_unit": dose_unit,
        "frequency": frequency,
        "duration_weeks": duration_weeks,
        "population": population,
        "effects": list(effects),
        "comparator": comparator,
        "effect_size": effect_size,
        "study_cited": study_cited,
    }


UP, SUP, SAME, DOWN = "increase", "support", "no_difference", "decrease"
D = "dsld"
ITEMS = [
    (D, 14657, "INCREASE MUSCLE STRENGTH", g(effects=[e("strength", N, UP)])),
    (
        D,
        15499,
        "ACCELERATES POWER AND RECOVERY FROM EXERCISE",
        g(effects=[e("power", N, UP), e("recovery", N, UP)]),
    ),
    (
        D,
        15499,
        "Adding the recommended amount of creatine to your daily regiment will help support your muscle strength, power and recovery from high-intensity exercise.",
        g(
            ["creatine"],
            frequency="daily",
            effects=[e("strength", N, SUP), e("power", N, SUP), e("recovery", N, SUP)],
        ),
    ),
    (
        D,
        15499,
        "Creatine also enhances the ability to produce higher muscular force, especially during short bouts of maximal exercise. This can result in increased reps during lifting!",
        g(
            ["creatine"],
            effects=[
                e("strength", "muscular force", UP),
                e("endurance", "reps", UP),
            ],
        ),
    ),
    (
        D,
        180771,
        "A study from the Journal of American Dietetic Association shows that creatine supplementation enhances muscular performance during high-intensity resistance exercise.",
        g(
            ["creatine"],
            effects=[e("performance", "resistance exercise", UP)],
            study_cited=True,
        ),
    ),
    (
        D,
        18479,
        "The cutting-edge creatine that is clinically proven to be more efficient than ordinary creatine monohydrate. Not only does more get into your muscles, it provides the power of 5 grams of creatine monohydrate in only 2 easy-to-swallow tablets!",
        g(
            ["creatine"],
            dose_amount=2,
            dose_unit="tablet",
            effects=[e("absorption", "creatine getting into muscles", UP)],
            comparator="5 grams of creatine monohydrate",
            study_cited=True,
        ),
    ),
    (
        D,
        19397,
        "5,250mg of Creatine Clinically Proven to Increase Strength & Recovery",
        g(
            ["creatine"],
            dose_amount=5250,
            dose_unit="mg",
            effects=[e("strength", N, UP), e("recovery", N, UP)],
            study_cited=True,
        ),
    ),
    (
        D,
        21015,
        "Creatine Monohydrate is the #1 supplement of choice by bodybuilders, powerlifters and endurance athletes for enhancing strength, power and size.",
        g(
            ["creatine"],
            form="creatine monohydrate",
            population="bodybuilders, powerlifters and endurance athletes",
            effects=[e("strength", N, UP), e("power", N, UP), e("muscle_mass", N, UP)],
        ),
    ),
    (
        D,
        223450,
        "In a clinical study of 17 healthy, young adults, muscle biopsy results revealed that GNC AMP Creatine HCl 189 resulted in 189% greater muscle creatine uptake relative to benchmark amounts of ordinary creatine monohydrate powder.",
        g(
            ["creatine"],
            form="creatine HCl",
            population="healthy young adults",
            effects=[e("absorption", "muscle creatine uptake", UP)],
            comparator="creatine monohydrate",
            effect_size="189%",
            study_cited=True,
        ),
    ),
    (
        D,
        25606,
        "This scientifically advanced complex has been clinically shown to dramatically increase bench press, vertical jump and 100 yard dash performance!",
        g(
            effects=[
                e("strength", "bench press", UP),
                e("power", "vertical jump", UP),
                e("speed", "100 yard dash", UP),
            ],
            study_cited=True,
        ),
    ),
    (
        D,
        25712,
        "30% INCREASE IN MUSCLE STRENGTH COMPARED TO PLACEBO",
        g(effects=[e("strength", N, UP)], comparator="placebo", effect_size="30%"),
    ),
    (
        D,
        25712,
        "An 8-week study of athletes performing an intense resistance exercise training regimen demonstrated that those using this proprietary module of whey protein and leucine had greater increases in muscle and strength and size than those on a placebo.",
        g(
            ["whey protein", "leucine"],
            duration_weeks=8,
            population="athletes doing intense resistance training",
            effects=[e("muscle_mass", N, UP), e("strength", N, UP)],
            comparator="placebo",
            study_cited=True,
        ),
    ),
    (
        D,
        25712,
        "In an eight-week randomized double-blind, placebo-controlled study of 30 healthy male volunteers comparing 1 set resistance training + active or carbohydrate placebo to 2 sets resistance training alone with no supplement, the active group showed equal gains in maximal muscle strength and muscle endurance compared to the control group.",
        g(
            duration_weeks=8,
            population="healthy male volunteers",
            effects=[
                e("strength", "maximal muscle strength", SAME),
                e("endurance", "muscle endurance", SAME),
            ],
            comparator="2 sets of resistance training without supplement",
            study_cited=True,
        ),
    ),
    (
        D,
        25712,
        "Digestive Enzyme Blend for 12% Greater Protein Breakdown",
        g(
            ["digestive enzyme blend"],
            effects=[e("other", "protein breakdown", UP)],
            effect_size="12%",
        ),
    ),
    (
        D,
        2608,
        "Strength Endurance Recovery No Loading- No Side Effects",
        g(effects=[e("strength"), e("endurance"), e("recovery"), e("side_effects", N, SAME)]),
    ),
    (
        D,
        2699,
        "In the body, creatine is converted to creatine phosphate which helps to fuel skeletal muscles and provides support for immediate energy production during high-intensity workouts",
        g(["creatine"], effects=[e("energy", "immediate energy production", SUP)]),
    ),
    (
        D,
        27358,
        "5250mg of Powerful Creatine + Amino Acids to Help Build Muscle",
        g(
            ["creatine", "amino acids"],
            dose_amount=5250,
            dose_unit="mg",
            effects=[e("muscle_mass", N, UP)],
        ),
    ),
    (
        D,
        31016,
        "Supplementing with creatine will also help replenish muscle creatine.",
        g(["creatine"], effects=[e("absorption", "muscle creatine", UP)]),
    ),
    (
        D,
        31127,
        "ENHANCE Power & Nutrient Delivery to Fuel Lean Muscle & Endurance",
        g(
            effects=[
                e("power", N, UP),
                e("absorption", "nutrient delivery", UP),
                e("muscle_mass", "lean muscle", UP),
                e("endurance", N, UP),
            ]
        ),
    ),
    (
        D,
        25595,
        "The components in this program help increase your endurance and provide the necessary firepower you need to boost your workouts.",
        g(effects=[e("endurance", N, UP), e("performance", N, UP)]),
    ),
    (
        D,
        221132,
        "Clinically studied ingredients backed by real science. More strength. More power. Bigger gains.",
        g(
            effects=[e("strength", N, UP), e("power", N, UP), e("muscle_mass", N, UP)],
            study_cited=True,
        ),
    ),
    (
        D,
        177867,
        "Increase strength and power",
        g(effects=[e("strength", N, UP), e("power", N, UP)]),
    ),
    (
        D,
        25731,
        "Creatine Monohydrate is the most heavily researched and trusted form of creatine, backed by hundreds of studies.",
        g(["creatine"], form="creatine monohydrate", study_cited=True),
    ),
    (
        D,
        21015,
        "HELPS IMPROVE ATHLETIC PERFORMANCE",
        g(effects=[e("performance", N, UP)]),
    ),
    (
        "curated",
        None,
        "Take 5 g of creatine monohydrate daily for 8 weeks to boost bench press strength.",
        g(
            ["creatine"],
            form="creatine monohydrate",
            dose_amount=5,
            dose_unit="g",
            frequency="daily",
            duration_weeks=8,
            effects=[e("strength", "bench press", UP)],
        ),
    ),
    (
        "curated",
        None,
        "3 g per day of creatine HCl improves sprint performance in female soccer players within 4 weeks.",
        g(
            ["creatine"],
            form="creatine HCl",
            dose_amount=3,
            dose_unit="g",
            frequency="daily",
            duration_weeks=4,
            population="female soccer players",
            effects=[e("speed", "sprint", UP)],
        ),
    ),
    (
        "curated",
        None,
        "Our buffered creatine works with 1/4 the dose of regular creatine and causes no bloating.",
        g(
            ["creatine"],
            form="buffered creatine",
            effects=[
                e("other", "effective at 1/4 the dose", N),
                e("side_effects", "bloating", SAME),
            ],
            comparator="regular creatine",
        ),
    ),
    (
        "curated",
        None,
        "Clinically shown to increase lean muscle mass by 2.3 kg in 12 weeks compared to placebo in older adults.",
        g(
            duration_weeks=12,
            population="older adults",
            effects=[e("muscle_mass", "lean muscle mass", UP)],
            comparator="placebo",
            effect_size="2.3 kg",
            study_cited=True,
        ),
    ),
    (
        "curated",
        None,
        "Creatine does not cause hair loss.",
        g(["creatine"], effects=[e("side_effects", "hair loss", SAME)]),
    ),
    (
        "curated",
        None,
        "750 mg creatine nitrate per serving for faster recovery between sets.",
        g(
            ["creatine"],
            form="creatine nitrate",
            dose_amount=750,
            dose_unit="mg",
            frequency="per serving",
            effects=[e("recovery", "between sets", UP)],
        ),
    ),
]

out = Path(__file__).with_name("m1_claims.jsonl")
with out.open("w", encoding="utf-8", newline="\n") as f:
    for i, (origin, dsld_id, text, gold) in enumerate(ITEMS, 1):
        reviewed = i in REVIEWED
        f.write(
            json.dumps(
                {
                    "id": f"m1-{i:02d}",
                    "origin": origin,
                    "dsld_id": dsld_id,
                    "text": text,
                    "provenance": "human_reviewed" if reviewed else "synthetic",
                    "review_status": "reviewed" if reviewed else "draft",
                    "reviewed_by": "Mohamed" if reviewed else None,
                    "schema_version": "claim-v2",
                    "gold": gold,
                },
                ensure_ascii=False,
            )
            + "\n"
        )
print(len(ITEMS), "items ->", out)
