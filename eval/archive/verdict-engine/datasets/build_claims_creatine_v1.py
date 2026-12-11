"""Build eval/datasets/claims_creatine_v1.jsonl: creatine claims with expected verdicts.

Expected verdicts follow the labelling guide in docs/evaluation.md (section 2.4, guide v1) and
judge the claim against the published evidence (ISSN position stand on creatine, 2017, and the
2021 review of common questions and misconceptions), with the product's dose and form applied as
the rule table does. Items are drafted by Claude and tagged `ai_drafted` until reviewed.

The 30 M1 benchmark claims keep their reviewed structured fields and go to the dev split only.
New items are split by a seeded random draw, stratified by expected verdict: 40% frozen.
Run: uv run python eval/datasets/build_claims_creatine_v1.py
"""

import json
import random
from pathlib import Path

OUT = Path("eval/datasets/claims_creatine_v1.jsonl")
M1 = Path("eval/bench/m1_claims.jsonl")
SEED = 20261209
GUIDE = "v1"

S, C, M, X, I, U = (  # noqa: E741
    "Supported",
    "Conditional support",
    "Mixed",
    "Contradicted",
    "Insufficient evidence",
    "Unable to assess",
)

M1_VERDICTS = {
    "m1-01": (S, "strength gains with 5 g monohydrate are well established"),
    "m1-02": (S, "power and recovery between high-intensity bouts"),
    "m1-03": (S, "strength, power and recovery from high-intensity exercise"),
    "m1-04": (S, "higher force and more repetitions in short maximal bouts"),
    "m1-05": (S, "performance in high-intensity resistance exercise"),
    "m1-06": (I, "superiority over monohydrate is not shown in human trials"),
    "m1-07": (S, "strength and recovery at 5.25 g"),
    "m1-08": (S, "strength, power and size"),
    "m1-09": (I, "one industry study; no independent human evidence of greater uptake"),
    "m1-10": (S, "bench press, jump and sprint performance"),
    "m1-11": (C, "direction supported; a 30% gain over placebo is far above typical results"),
    "m1-12": (S, "protein with resistance training increases muscle size and strength"),
    "m1-13": (U, "the comparator is a different training volume, not placebo"),
    "m1-14": (I, "no studies of the enzyme blend in the library"),
    "m1-15": (M, "strength is supported; endurance and 'no side effects' are not"),
    "m1-16": (S, "phosphocreatine fuels short high-intensity work"),
    "m1-17": (S, "muscle building with 5.25 g creatine and training"),
    "m1-18": (S, "supplementation raises muscle creatine"),
    "m1-19": (M, "power is supported; nutrient delivery and endurance are not"),
    "m1-20": (M, "endurance benefits are not consistent"),
    "m1-21": (S, "strength and power"),
    "m1-22": (S, "strength and power"),
    "m1-23": (U, "a statement about research volume, not an effect"),
    "m1-24": (S, "athletic performance in high-intensity exercise"),
    "m1-25": (S, "5 g daily for 8 weeks increases bench press strength"),
    "m1-26": (C, "creatine helps sprints, but the HCl form at 3 g is not shown to"),
    "m1-27": (X, "buffered creatine is not more effective at a lower dose (Jagim 2012)"),
    "m1-28": (C, "older adults gain lean mass, typically less than 2.3 kg"),
    "m1-29": (I, "no trial measured hair loss"),
    "m1-30": (C, "750 mg is far below studied doses; nitrate form not studied for this"),
}

# (id, dsld_id or None, text, expected verdict, rationale)
NEW: list[tuple[str, int | None, str, str, str]] = [
    ("c01", 36869, "Increase Lean Muscle Mass", S, "5 g monohydrate with training"),
    ("c02", 36869, "Enhances Performance", S, "high-intensity performance"),
    ("c03", 70290, "Increases muscle gain and strength", S, "4.2 g monohydrate"),
    ("c04", 70290, "Improves energy levels & recovery", I, "'energy levels' is not measured"),
    ("c05", 77299, "Drives explosive muscle power", S, "power output"),
    ("c06", 77299, "Helps speed recovery between sets", S, "faster phosphocreatine resynthesis"),
    ("c07", 203266, "Helps generate ATP for energy", S, "phosphocreatine regenerates ATP"),
    (
        "c08",
        77263,
        "Supplementing with Prolab Creatine Monohydrate helps to supersaturate muscles with "
        "rapid-fueling creatine - driving improved muscle power output, explosive strength and "
        "rapid intra-workout recovery.",
        S,
        "muscle creatine, power, strength",
    ),
    ("c09", 199426, "Creatine supplementation supports healthy muscle.", C, "pyruvate form"),
    ("c10", 18407, "Helps to Increase Muscle Strength and Energy", S, "5 g monohydrate"),
    (
        "c11",
        12734,
        "Creatine may be especially useful for those doing short-term, intense (anaerobic) "
        "exercise, such as weight lifting, football, basketball, swimming, skiing and cycling.",
        S,
        "benefits are largest in short intense exercise",
    ),
    ("c12", 74819, "Delicious chew supports muscle energy & athletic performance", C, "HCl form"),
    ("c13", 13122, "Increased Bioavailability", X, "Kre-Alkalyn: no better uptake (Jagim 2012)"),
    ("c14", 208368, "Support to build lean muscle & strength", S, "whey protein with creatine"),
    (
        "c15",
        256677,
        "Provides fuel for short-burst activities such as sprinting and lifting.",
        S,
        "phosphocreatine system",
    ),
    ("c16", 17971, "Superior Plasma Uptake", I, "no independent human comparison for HCl"),
    ("c17", 17971, "Promote Strength, Endurance & Muscle Recovery", C, "750 mg HCl per serving"),
    ("c18", 73933, "Not all Creatine HCl is created equal", U, "no effect stated"),
    ("c19", 200427, "Enhances muscular performance", S, "6 g monohydrate"),
    ("c20", 59850, "Provides Energy and Healthy Muscle Support", C, "879 mg per serving"),
    (
        "c21",
        228988,
        "Good creatine practice - Time on should equal time off.",
        I,
        "no cycling data",
    ),
    ("c22", 1917, "CLINICALLY ADVANCED CREATINE", U, "no effect stated"),
    ("c23", 17664, "RESULTS . . . PERIOD!", U, "no effect stated"),
    ("c24", 53444, "Pharmaceutical Grade", U, "quality statement, no effect"),
    (
        "c25",
        67310,
        "Several high-quality formulas in one convenient pack for maximum training support that "
        "boosts power and improves performance.",
        C,
        "1.25 g PEG creatine per serving",
    ),
    (
        "c26",
        None,
        "Creatine monohydrate supplementation increases maximal strength in resistance-trained "
        "adults.",
        S,
        "ISSN position stand",
    ),
    (
        "c27",
        None,
        "Creatine supplementation increases lean body mass when combined with resistance training.",
        S,
        "ISSN position stand",
    ),
    ("c28", None, "Creatine supplementation improves repeated sprint performance.", S, "ISSN"),
    (
        "c29",
        None,
        "Creatine supplementation improves endurance performance in events lasting over an hour.",
        X,
        "no benefit in prolonged aerobic events",
    ),
    ("c30", None, "Creatine supplementation damages the kidneys of healthy adults.", X, "safety"),
    ("c31", None, "Creatine supplementation causes dehydration and muscle cramps.", X, "safety"),
    ("c32", None, "Creatine causes hair loss.", I, "one study of DHT; hair not measured"),
    (
        "c33",
        None,
        "Creatine supplementation improves memory in healthy young adults.",
        M,
        "small and inconsistent effects",
    ),
    ("c34", None, "Creatine supplementation improves memory in older adults.", S, "meta-analysis"),
    (
        "c35",
        None,
        "Creatine supplementation reduces symptoms of depression.",
        I,
        "few small trials",
    ),
    (
        "c36",
        None,
        "Creatine supplementation increases body weight in the first week through water retention.",
        S,
        "early weight gain is mostly water",
    ),
    (
        "c37",
        None,
        "Creatine hydrochloride is more effective than creatine monohydrate for strength gains.",
        I,
        "few small trials, no superiority shown",
    ),
    (
        "c38",
        None,
        "A loading phase of 20 g per day for 5 to 7 days saturates muscle creatine faster than "
        "3 g per day.",
        S,
        "Hultman 1996",
    ),
    ("c39", None, "Creatine supplementation improves aerobic capacity (VO2max).", X, "no effect"),
    (
        "c40",
        None,
        "Creatine supplementation increases muscle phosphocreatine content.",
        S,
        "biopsy studies",
    ),
    (
        "c41",
        None,
        "Creatine supplementation improves muscle strength in older adults doing resistance "
        "training.",
        S,
        "meta-analyses",
    ),
    (
        "c42",
        None,
        "Creatine supplementation reduces markers of muscle damage after exercise.",
        M,
        "inconsistent results",
    ),
    (
        "c43",
        None,
        "Taking creatine with caffeine cancels out its strength benefits.",
        I,
        "early studies only",
    ),
    ("c44", None, "Creatine supplementation improves vertical jump height.", S, "meta-analysis"),
    (
        "c45",
        None,
        "Creatine supplementation is safe for long-term use in healthy adults at recommended "
        "doses.",
        S,
        "ISSN position stand",
    ),
    ("c46", None, "Creatine supplementation increases testosterone levels.", X, "mostly no change"),
    (
        "c47",
        None,
        "Creatine supplementation reduces fatigue in people with long COVID.",
        I,
        "one small trial",
    ),
    (
        "c48",
        None,
        "Creatine ethyl ester is absorbed better than creatine monohydrate.",
        X,
        "Spillane 2009: it degrades to creatinine",
    ),
]


def main() -> None:
    items = []
    for line in M1.read_text(encoding="utf-8").splitlines():
        m1 = json.loads(line)
        verdict, why = M1_VERDICTS[m1["id"]]
        items.append(
            {
                "id": m1["id"],
                "ingredient": "creatine",
                "origin": m1["origin"],
                "dsld_id": m1.get("dsld_id"),
                "text": m1["text"],
                "split": "dev",
                "expected_verdict": verdict,
                "rationale": why,
                "fields": m1["gold"],
                "fields_provenance": m1["provenance"],
                "verdict_provenance": "ai_drafted",
                "guide_version": GUIDE,
            }
        )
    rng = random.Random(SEED)
    by_verdict: dict[str, list[tuple[str, int | None, str, str, str]]] = {}
    for row in NEW:
        by_verdict.setdefault(row[3], []).append(row)
    frozen: set[str] = set()
    for rows in by_verdict.values():
        ids = [r[0] for r in rows]
        rng.shuffle(ids)
        frozen.update(ids[: round(len(ids) * 0.4)])
    for cid, dsld_id, text, verdict, why in NEW:
        items.append(
            {
                "id": cid,
                "ingredient": "creatine",
                "origin": "dsld" if dsld_id else "curated",
                "dsld_id": dsld_id,
                "text": text,
                "split": "frozen" if cid in frozen else "dev",
                "expected_verdict": verdict,
                "rationale": why,
                "fields": None,
                "fields_provenance": None,
                "verdict_provenance": "ai_drafted",
                "guide_version": GUIDE,
            }
        )
    OUT.write_text("".join(json.dumps(i) + "\n" for i in items), encoding="utf-8", newline="\n")
    n_frozen = sum(i["split"] == "frozen" for i in items)
    print(f"{len(items)} items, {n_frozen} frozen -> {OUT}")


if __name__ == "__main__":
    main()
