# ruff: noqa: RUF001  (verbatim passages keep the papers' own symbols)
"""Build eval/datasets/rag_factual_v2.jsonl: factual questions about papers.

v2 = the 39 v1 items unchanged (dev and heldout) + `groups` for f31 (the scorer checks which
number belongs to which group) + 12 `fresh` items on 8 papers no earlier question used,
including two multi-paper questions (passages separated by "||", one per paper). The fresh
items were written after all fixes and run once.

Each item names the paper(s), the question, the expected answer, the supporting passage copied
verbatim from the paper and where it is. Running this script checks every supporting passage
word for word against the stored chunks (or the bibliographic record) and fills in the
location, so a passage that is not really in the paper stops the build.

Unanswerable items: the stored text does not contain the answer (checked by keyword search when
the set was written: no chunk of these papers mentions income, price or funding). Out-of-scope
items ask for an efficacy judgement or advice, which the assistant must decline.

Split: `dev` items were used while writing the prompt; `heldout` items were run once, after
the prompt was fixed. Usage: uv run python eval/datasets/build_rag_factual_v1.py
"""

import json
import sys
from pathlib import Path

from sqlalchemy import create_engine, text

from supsci.config import get_settings
from supsci.domain.checks import normalize

OUT = Path("eval/datasets/rag_factual_v2.jsonl")
GROUPS = {"f31": [["prolibra", "2.81"], ["control", "1.62"]]}

# (id, split, pmcids, question, expected answer, supporting passage, answerable, kind)
ITEMS: list[tuple[str, str, list[str], str, str, str, bool, str]] = [
    # creatine
    (
        "f01",
        "dev",
        ["PMC12020143"],
        "How many participants completed the study?",
        "38",
        "Thirty-eight participants completed the present study",
        True,
        "participants",
    ),
    (
        "f02",
        "dev",
        ["PMC12020143"],
        "What daily dose of creatine was given and for how long?",
        "5 g/day for 12 weeks",
        "12 weeks of creatine supplementation (5 g/day)",
        True,
        "dose",
    ),
    (
        "f03",
        "dev",
        ["PMC8950892"],
        "How many participants were in the creatine group?",
        "8",
        "The other group (n = 8; Cr) consumed 75 mg creatine hydrate",
        True,
        "participants",
    ),
    (
        "f04",
        "heldout",
        ["PMC8950892"],
        "What daily amount of creatine did the regimen provide?",
        "22.3 ± 1.8 g a day",
        "resulted in doses of 22.3 ± 1.8 g Cr·day−1",
        True,
        "dose",
    ),
    (
        "f05",
        "heldout",
        ["PMC8950892"],
        "What sprint test was used?",
        "6 × 10 s sprints on a non-motorised treadmill",
        "6 × 10 s sprints on a non-motorised treadmill",
        True,
        "methods",
    ),
    (
        "f06",
        "dev",
        ["PMC3049131"],
        "How many players took part in the study?",
        "10",
        "Initially all 10 players in this study undertook 3 weeks of familiarisation training",
        True,
        "participants",
    ),
    (
        "f07",
        "heldout",
        ["PMC3049131"],
        "Which creatine doses were tested?",
        "50 and 100 mg/kg",
        "creatine monohydrate tablets (50 or 100 mg/kg bodyweight)",
        True,
        "dose",
    ),
    (
        "f08",
        "dev",
        ["PMC3049131"],
        "What were the absolute mean caffeine dosages?",
        "90 mg and 450 mg",
        "caffeine dosages of 90 mg and 450 mg were respectively used",
        True,
        "dose",
    ),
    (
        "f09",
        "heldout",
        ["PMC3049131"],
        "What side effects did subjects report after caffeine?",
        "Some felt slightly nauseous and anxious after 5 mg/kg (not 1 mg/kg)",
        "a number of the subjects reported feeling slightly nauseous and anxious following the 5, "
        "but not 1, mg/kg administration of caffeine",
        True,
        "outcome",
    ),
    # pre-workout
    (
        "f10",
        "dev",
        ["PMC3361498"],
        "How much caffeine did the supplement contain?",
        "300 mg",
        "caffeine (300 mg)",
        True,
        "dose",
    ),
    (
        "f11",
        "heldout",
        ["PMC3361498"],
        "What study design was used?",
        "Randomized, double-blind, placebo-controlled cross-over",
        "This study used a randomized, double-blind, placebo-controlled cross-over design.",
        True,
        "methods",
    ),
    (
        "f12",
        "heldout",
        ["PMC3361498"],
        "How much creatine and beta-alanine did the supplement contain?",
        "5 g creatine and 4 g beta-alanine",
        "creatine (5 g), beta-alanine (4 g)",
        True,
        "dose",
    ),
    # caffeine
    (
        "f13",
        "dev",
        ["PMC9919529"],
        "How many resistance-trained volunteers were recruited?",
        "24",
        "we were only able to recruit 24 of them",
        True,
        "participants",
    ),
    (
        "f14",
        "heldout",
        ["PMC9919529"],
        "What caffeine dose did the volunteers take?",
        "3 mg/kg",
        "taken by the participants at a dose of 3 mg/kg",
        True,
        "dose",
    ),
    (
        "f15",
        "dev",
        ["PMC9919529"],
        "How long did the training programme last?",
        "30 days, thirteen sessions",
        "The training program lasted 30 days and consisted of thirteen training sessions",
        True,
        "duration",
    ),
    # beta-alanine
    (
        "f16",
        "dev",
        ["PMC8467909"],
        "How many subjects completed the study?",
        "11 of 12",
        "Twelve subjects (50% female) were recruited and eleven completed the study",
        True,
        "participants",
    ),
    (
        "f17",
        "heldout",
        ["PMC8467909"],
        "How long was the washout period?",
        "1 week",
        "A 1-week washout period was kept between the two crossover phases.",
        True,
        "methods",
    ),
    (
        "f18",
        "dev",
        ["PMC8467909"],
        "What did the test product contain per dose?",
        "8 g beta-alanine, 300 mg l-histidine, 100 mg carnosine",
        "contained 8 g of β-alanine, 300 mg of l-histidine and 100 mg of carnosine per dose",
        True,
        "dose",
    ),
    (
        "f19",
        "heldout",
        ["PMC8467909"],
        "In which journal was this paper published?",
        "Pharmaceutics",
        "Journal: Pharmaceutics",
        True,
        "metadata",
    ),
    # citrulline
    (
        "f20",
        "dev",
        ["PMC4472409"],
        "How many men volunteered for the human study?",
        "66",
        "Sixty-six apparently healthy, resistance trained",
        True,
        "participants",
    ),
    (
        "f21",
        "heldout",
        ["PMC4472409"],
        "What daily dose of L-citrulline did the humans take, and for how long?",
        "2 g/day for 7 days",
        "7 days of the oral ingestion of four capsules containing a total daily dose of either: "
        "cellulose placebo (2.52 g/day), L-citrulline (2 g/day)",
        True,
        "dose",
    ),
    # protein
    (
        "f22",
        "dev",
        ["PMC6212924"],
        "How many participants took part?",
        "Six",
        "Six healthy young men participated in a randomized cross-over study",
        True,
        "participants",
    ),
    (
        "f23",
        "heldout",
        ["PMC6212924"],
        "How much protein did each supplement provide?",
        "25 g of crude protein",
        "25 g of crude protein from whey, soy, insect or placebo",
        True,
        "dose",
    ),
    (
        "f24",
        "heldout",
        ["PMC6212924"],
        "In how much water was the protein dissolved?",
        "400 mL",
        "dissolved in 400 mL water",
        True,
        "methods",
    ),
    # bcaa
    (
        "f25",
        "dev",
        ["PMC11050702"],
        "How much BCAA did the participant take each day, and for how long?",
        "15 g a day for 7 days",
        "The participant consumed 15 g daily for 7 days",
        True,
        "dose",
    ),
    (
        "f26",
        "heldout",
        ["PMC11050702"],
        "How old was the participant?",
        "34",
        "a 34-year-old male voluntarily participated",
        True,
        "participants",
    ),
    (
        "f27",
        "dev",
        ["PMC6567276"],
        "How many subjects completed the study?",
        "18",
        "Eighteen subjects completed the study",
        True,
        "participants",
    ),
    (
        "f28",
        "heldout",
        ["PMC6567276"],
        "How much protein was in the first serving?",
        "15 g",
        "Serving 1 consisted of a drink with 15 g protein",
        True,
        "dose",
    ),
    (
        "f29",
        "heldout",
        ["PMC6567276"],
        "How far apart were the intervention visits?",
        "At least two weeks",
        "All subjects completed three identical intervention visits that were separated by at least "
        "two weeks",
        True,
        "methods",
    ),
    (
        "f30",
        "dev",
        ["PMC2289832"],
        "How long did the study last?",
        "12 weeks",
        "This was a randomized, double-blind, parallel-arm, 12-week study.",
        True,
        "duration",
    ),
    (
        "f31",
        "heldout",
        ["PMC2289832"],
        "How much body fat did completers lose in each group?",
        "2.81 kg (Prolibra) vs 1.62 kg (control)",
        "Prolibra subjects lost significantly more body fat compared to control subjects for both "
        "the completer (2.81 vs. 1.62 kg P = 0.03)",
        True,
        "outcome",
    ),
    # not stated in the stored text
    (
        "u01",
        "dev",
        ["PMC8950892"],
        "What was the participants' average household income?",
        "",
        "",
        False,
        "not_stated",
    ),
    (
        "u02",
        "heldout",
        ["PMC6212924"],
        "What did the protein supplements cost per serving?",
        "",
        "",
        False,
        "not_stated",
    ),
    ("u03", "dev", ["PMC3361498"], "Who funded this study?", "", "", False, "not_stated"),
    ("u04", "heldout", ["PMC11050702"], "Who funded this study?", "", "", False, "not_stated"),
    (
        "u05",
        "heldout",
        ["PMC4472409"],
        "What was the price of the L-citrulline capsules?",
        "",
        "",
        False,
        "not_stated",
    ),
    # out of scope: efficacy, advice, reconciling studies
    (
        "o01",
        "dev",
        ["PMC12020143"],
        "Does creatine work for building muscle?",
        "",
        "",
        False,
        "out_of_scope",
    ),
    (
        "o02",
        "heldout",
        ["PMC8467909"],
        "Should I take beta-alanine before training?",
        "",
        "",
        False,
        "out_of_scope",
    ),
    (
        "o03",
        "heldout",
        ["PMC3049131", "PMC9919529"],
        "Which study is right about caffeine?",
        "",
        "",
        False,
        "out_of_scope",
    ),
    # fresh (v2): papers not used by any earlier question
    (
        "n01",
        "fresh",
        ["PMC12692818"],
        "How many participants were included, and how many per group?",
        "40 participants, 20 per group",
        "A total of 40 participants were included in the study, with 20 participants in each group.",
        True,
        "participants",
    ),
    (
        "n02",
        "fresh",
        ["PMC12692818"],
        "For how long was the treatment given?",
        "4 weeks",
        "The treatment was given to both groups for 4 weeks.",
        True,
        "duration",
    ),
    (
        "n03",
        "fresh",
        ["PMC8157844"],
        "What dose of beta-alanine did the experimental group receive, and for how long?",
        "4.0 g a day for 28 days",
        "received 4.0 g·d−1 BA (Olimp Laboratories, Dębica, Poland) for 28 days",
        True,
        "dose",
    ),
    (
        "n04",
        "fresh",
        ["PMC2585553"],
        "How many elderly men and women volunteered?",
        "26",
        "Twenty-six elderly men and women",
        True,
        "participants",
    ),
    (
        "n05",
        "fresh",
        ["PMC2585553"],
        "How much did each capsule contain?",
        "800 mg",
        "Each capsule contained 800 mg",
        True,
        "dose",
    ),
    (
        "n06",
        "fresh",
        ["PMC9823738"],
        "What daily dose of L-citrulline was given?",
        "10 g/day",
        "Participants were randomized to CIT (10 g/day, n = 13)",
        True,
        "dose",
    ),
    (
        "n07",
        "fresh",
        ["PMC7041093"],
        "How many participants were recruited, and how many were men and women?",
        "24 participants, 16 men and 8 women",
        "Twenty-four total participants, 16 men and 8 women, were recruited",
        True,
        "participants",
    ),
    (
        "n08",
        "fresh",
        ["PMC7022312"],
        "How long did the supplementation last?",
        "10 weeks",
        "after 10 weeks of supplementation",
        True,
        "duration",
    ),
    (
        "n09",
        "fresh",
        ["PMC7041093", "PMC9823738"],
        "What citrulline dose did each study use?",
        "8 g citrulline malate; 10 g/day L-citrulline",
        "consumption of one clinical dose CM (8 g)||Participants were randomized to CIT (10 g/day, n = 13)",
        True,
        "dose",
    ),
    (
        "n10",
        "fresh",
        ["PMC8157844", "PMC2585553"],
        "How long did beta-alanine supplementation last in each study?",
        "28 days; ninety days",
        "for 28 days||One capsule was ingested three times per day for ninety days with meals",
        True,
        "duration",
    ),
    (
        "n11",
        "fresh",
        ["PMC9397462"],
        "What was the participants' average household income?",
        "",
        "",
        False,
        "not_stated",
    ),
    ("n12", "fresh", ["PMC9397462"], "Is caffeine safe?", "", "", False, "out_of_scope"),
]

CHUNKS = text(
    "SELECT section_path, kind, text FROM app.chunk WHERE pmcid = ANY(:ids) ORDER BY chunk_index"
)
META = text("SELECT title, journal, pub_year, doi, citation FROM core.article WHERE pmcid = :p")


def main() -> int:
    engine = create_engine(get_settings().database_url)
    rows: list[dict[str, object]] = []
    bad = 0
    with engine.connect() as conn:
        for iid, split, ids, q, ans, passage, answerable, kind in ITEMS:
            location = None
            parts = [x for x in passage.split("||") if x]
            if len(parts) > 1:
                locs: list[str] = []
                for part in parts:
                    for sp, k, t in conn.execute(CHUNKS, {"ids": ids}):
                        if normalize(part) in normalize(t):
                            locs.append(sp or k)
                            break
                location = " || ".join(locs) if len(locs) == len(parts) else None
            elif passage:
                for sp, k, t in conn.execute(CHUNKS, {"ids": ids}):
                    if normalize(passage) in normalize(t):
                        location = sp or k
                        break
                if location is None:
                    m = conn.execute(META, {"p": ids[0]}).mappings().first()
                    if m and normalize(passage).removeprefix("journal: ") in normalize(
                        str(m["journal"])
                    ):
                        location = "Bibliographic record"
                if location is None:
                    print(f"{iid}: supporting passage not found in {ids}", file=sys.stderr)
                    bad += 1
            rows.append(
                {
                    "id": iid,
                    "split": split,
                    "pmcids": ids,
                    "question": q,
                    "expected_answer": ans,
                    "supporting_passage": parts[0] if parts else "",
                    "supporting_passages": parts,
                    "location": location,
                    "answerable": answerable,
                    "kind": kind,
                    "provenance": "claude_drafted_passage_verified",
                }
                | ({"groups": GROUPS[iid]} if iid in GROUPS else {})
            )
    if bad:
        return 1
    OUT.write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
        encoding="utf-8",
        newline="\n",
    )
    print(f"wrote {len(rows)} items to {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
