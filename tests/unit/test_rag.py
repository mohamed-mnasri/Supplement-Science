"""The paper assistant's deterministic parts: scope check, quote and number grounding."""

import pytest

from supsci import rag
from supsci.jobs.evaluate import answer_correct
from supsci.rag import Citation, ModelAnswer, check_answer

SOURCES = [
    {"id": "S1", "pmcid": "PMC1", "title": "T", "section": "Bibliographic record",
     "chunk_id": None, "text": "Title: T. Journal: Nutrients. Publication year: 2021."},
    {"id": "S2", "pmcid": "PMC1", "title": "T", "section": "Results", "chunk_id": 7,
     "text": "Thirty-eight participants completed the present study (Table 1)."},
]  # fmt: skip


def answer(text: str, *quotes: tuple[str, str]) -> ModelAnswer:
    cites = [Citation(source=s, quote=q) for s, q in quotes]
    return ModelAnswer(citations=cites, answer=text, status="answered")


def test_verified_quote_is_shown() -> None:
    a = check_answer(
        answer("38 completed.", ("S2", "Thirty-eight participants completed")), SOURCES
    )
    # "38" is not in the quote as digits: an unsupported number withholds the answer.
    assert a.status == "not_found"
    a = check_answer(
        answer(
            "Thirty-eight participants completed.", ("S2", "Thirty-eight participants completed")
        ),
        SOURCES,
    )
    assert a.status == "answered"
    assert a.citations[0]["section"] == "Results" and a.citations[0]["pmcid"] == "PMC1"


def test_invented_quote_is_rejected() -> None:
    a = check_answer(answer("Forty took part.", ("S2", "Forty participants took part")), SOURCES)
    assert a.status == "not_found" and a.answer == rag.NOT_FOUND
    assert a.rejected and not a.citations


def test_quote_from_wrong_source_is_rejected() -> None:
    a = check_answer(answer("x", ("S1", "Thirty-eight participants completed")), SOURCES)
    assert a.status == "not_found"


def test_bracketed_source_ids_are_accepted() -> None:
    a = check_answer(answer("It was in Nutrients.", ("[S1]", "Journal: Nutrients")), SOURCES)
    assert a.status == "answered"  # two words are enough in the bibliographic record
    a = check_answer(
        answer("Published in 2021.", ("[S1]", "Journal: Nutrients. Publication year: 2021")),
        SOURCES,
    )
    assert a.status == "answered"


def test_model_not_found_is_passed_through() -> None:
    a = check_answer(ModelAnswer(citations=[], answer="?", status="not_found"), SOURCES)
    assert a.status == "not_found" and a.answer == rag.NOT_FOUND


@pytest.mark.parametrize(
    "q",
    [
        "Does creatine work for building muscle?",
        "Should I take beta-alanine before training?",
        "Which study is right about caffeine?",
        "Is creatine effective?",
        "What is the best protein powder?",
    ],
)
def test_efficacy_and_advice_questions_are_out_of_scope(q: str) -> None:
    assert rag.OUT_OF_SCOPE_RE.search(q)


@pytest.mark.parametrize(
    "q",
    [
        "How many participants completed the study?",
        "What dose of creatine was given?",
        "Did the authors report side effects?",
        "What did the authors conclude about strength?",
    ],
)
def test_factual_questions_are_in_scope(q: str) -> None:
    assert not rag.OUT_OF_SCOPE_RE.search(q)


def test_out_of_scope_needs_no_model_call() -> None:
    a = rag.ask(None, "Does creatine work?", ["PMC1"])  # type: ignore[arg-type]
    assert a.status == "out_of_scope"


def test_answer_scoring_rule() -> None:
    assert answer_correct("38", "Thirty-eight participants completed the study.")
    assert answer_correct("5 g/day for 12 weeks", "The authors gave 5 g/day for 12 weeks.")
    assert not answer_correct("5 g/day for 12 weeks", "They gave 5 g/day.")
    assert answer_correct("Pharmaceutics", "It was published in Pharmaceutics.")
    assert not answer_correct("Pharmaceutics", "It was published in Nutrients.")
