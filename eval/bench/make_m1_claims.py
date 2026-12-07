"""Writes eval/bench/m1_claims.jsonl. Gold answers drafted by Claude; review_status
stays "draft" until Mohamed checks them. Development benchmark only, never the frozen set."""

import json
from pathlib import Path

N = None


def g(
    ingredients=N,
    form=N,
    dose_amount=N,
    dose_unit=N,
    duration_weeks=N,
    population=N,
    outcomes=(),
    comparator=N,
    direction=N,
    effect_size=N,
    study_cited=False,
):
    return {
        "ingredients": list(ingredients) if ingredients else None,
        "form": form,
        "dose_amount": dose_amount,
        "dose_unit": dose_unit,
        "duration_weeks": duration_weeks,
        "population": population,
        "outcomes": sorted(outcomes),
        "comparator": comparator,
        "direction": direction,
        "effect_size": effect_size,
        "study_cited": study_cited,
    }


D = "dsld"
ITEMS = [
    (D, 14657, "INCREASE MUSCLE STRENGTH", g(outcomes=["strength"], direction="increase")),
    (
        D,
        15499,
        "ACCELERATES POWER AND RECOVERY FROM EXERCISE",
        g(outcomes=["power", "recovery"], direction="increase"),
    ),
    (
        D,
        15499,
        "Adding the recommended amount of creatine to your daily regiment will help support your muscle strength, power and recovery from high-intensity exercise.",
        g(["creatine"], outcomes=["strength", "power", "recovery"], direction="support"),
    ),
    (
        D,
        15499,
        "Creatine also enhances the ability to produce higher muscular force, especially during short bouts of maximal exercise. This can result in increased reps during lifting!",
        g(["creatine"], outcomes=["strength"], direction="increase"),
    ),
    (
        D,
        180771,
        "A study from the Journal of American Dietetic Association shows that creatine supplementation enhances muscular performance during high-intensity resistance exercise.",
        g(["creatine"], outcomes=["performance"], direction="increase", study_cited=True),
    ),
    (
        D,
        18479,
        "The cutting-edge creatine that is clinically proven to be more efficient than ordinary creatine monohydrate. Not only does more get into your muscles, it provides the power of 5 grams of creatine monohydrate in only 2 easy-to-swallow tablets!",
        g(
            ["creatine"],
            outcomes=["absorption"],
            comparator="creatine monohydrate",
            direction="increase",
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
            outcomes=["strength", "recovery"],
            direction="increase",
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
            outcomes=["strength", "power", "muscle_mass"],
            direction="increase",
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
            outcomes=["absorption"],
            comparator="creatine monohydrate",
            direction="increase",
            effect_size="189%",
            study_cited=True,
        ),
    ),
    (
        D,
        25606,
        "This scientifically advanced complex has been clinically shown to dramatically increase bench press, vertical jump and 100 yard dash performance!",
        g(outcomes=["strength", "power", "speed"], direction="increase", study_cited=True),
    ),
    (
        D,
        25712,
        "30% INCREASE IN MUSCLE STRENGTH COMPARED TO PLACEBO",
        g(outcomes=["strength"], comparator="placebo", direction="increase", effect_size="30%"),
    ),
    (
        D,
        25712,
        "An 8-week study of athletes performing an intense resistance exercise training regimen demonstrated that those using this proprietary module of whey protein and leucine had greater increases in muscle and strength and size than those on a placebo.",
        g(
            ["whey protein", "leucine"],
            duration_weeks=8,
            population="athletes doing intense resistance training",
            outcomes=["muscle_mass", "strength"],
            comparator="placebo",
            direction="increase",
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
            outcomes=["strength", "endurance"],
            comparator="2 sets of resistance training without supplement",
            direction="no_difference",
            study_cited=True,
        ),
    ),
    (
        D,
        25712,
        "Digestive Enzyme Blend for 12% Greater Protein Breakdown",
        g(["digestive enzyme blend"], outcomes=["other"], direction="increase", effect_size="12%"),
    ),
    (
        D,
        2608,
        "Strength Endurance Recovery No Loading- No Side Effects",
        g(outcomes=["strength", "endurance", "recovery", "side_effects"]),
    ),
    (
        D,
        2699,
        "In the body, creatine is converted to creatine phosphate which helps to fuel skeletal muscles and provides support for immediate energy production during high-intensity workouts",
        g(["creatine"], outcomes=["energy"], direction="support"),
    ),
    (
        D,
        27358,
        "5250mg of Powerful Creatine + Amino Acids to Help Build Muscle",
        g(
            ["creatine", "amino acids"],
            dose_amount=5250,
            dose_unit="mg",
            outcomes=["muscle_mass"],
            direction="increase",
        ),
    ),
    (
        D,
        31016,
        "Supplementing with creatine will also help replenish muscle creatine.",
        g(["creatine"], outcomes=["absorption"], direction="increase"),
    ),
    (
        D,
        31127,
        "ENHANCE Power & Nutrient Delivery to Fuel Lean Muscle & Endurance",
        g(outcomes=["power", "absorption", "muscle_mass", "endurance"], direction="increase"),
    ),
    (
        D,
        25595,
        "The components in this program help increase your endurance and provide the necessary firepower you need to boost your workouts.",
        g(outcomes=["endurance", "performance"], direction="increase"),
    ),
    (
        D,
        221132,
        "Clinically studied ingredients backed by real science. More strength. More power. Bigger gains.",
        g(outcomes=["strength", "power", "muscle_mass"], direction="increase", study_cited=True),
    ),
    (
        D,
        177867,
        "Increase strength and power",
        g(outcomes=["strength", "power"], direction="increase"),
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
        g(outcomes=["performance"], direction="increase"),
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
            duration_weeks=8,
            outcomes=["strength"],
            direction="increase",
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
            duration_weeks=4,
            population="female soccer players",
            outcomes=["speed"],
            direction="increase",
        ),
    ),
    (
        "curated",
        None,
        "Our buffered creatine works with 1/4 the dose of regular creatine and causes no bloating.",
        g(
            ["creatine"],
            form="buffered creatine",
            outcomes=["side_effects"],
            comparator="regular creatine",
            direction="decrease",
        ),
    ),
    (
        "curated",
        None,
        "Clinically shown to increase lean muscle mass by 2.3 kg in 12 weeks compared to placebo in older adults.",
        g(
            duration_weeks=12,
            population="older adults",
            outcomes=["muscle_mass"],
            comparator="placebo",
            direction="increase",
            effect_size="2.3 kg",
            study_cited=True,
        ),
    ),
    (
        "curated",
        None,
        "Creatine does not cause hair loss.",
        g(["creatine"], outcomes=["side_effects"], direction="no_difference"),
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
            outcomes=["recovery"],
            direction="increase",
        ),
    ),
]

out = Path(__file__).with_name("m1_claims.jsonl")
with out.open("w", encoding="utf-8", newline="\n") as f:
    for i, (origin, dsld_id, text, gold) in enumerate(ITEMS, 1):
        f.write(
            json.dumps(
                {
                    "id": f"m1-{i:02d}",
                    "origin": origin,
                    "dsld_id": dsld_id,
                    "text": text,
                    "provenance": "synthetic",
                    "review_status": "draft",
                    "gold": gold,
                },
                ensure_ascii=False,
            )
            + "\n"
        )
print(len(ITEMS), "items ->", out)
