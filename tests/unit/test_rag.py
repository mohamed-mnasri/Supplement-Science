"""The paper assistant's deterministic parts: scope, quote verification, answer grounding."""

from typing import Any

import httpx
import pytest

from supsci import rag
from supsci.rag import Citation, ModelAnswer, check_answer

PASSAGE = (
    "Participants received 5 g of creatine per day for 12 weeks. "
    "The placebo group contained 20 participants."
)
SOURCES = [
    {"id": "S1", "pmcid": "PMC1", "title": "T", "section": "Bibliographic record",
     "chunk_id": None, "text": "Title: T. Journal: Nutrients. Publication year: 2021."},
    {"id": "S2", "pmcid": "PMC1", "title": "T", "section": "Methods", "chunk_id": 7,
     "text": PASSAGE},
]  # fmt: skip
Q1 = ("S2", "Participants received 5 g of creatine per day for 12 weeks.")
Q2 = ("S2", "The placebo group contained 20 participants.")


def answer(text: str, *quotes: tuple[str, str]) -> ModelAnswer:
    cites = [Citation(source=s, quote=q) for s, q in quotes]
    return ModelAnswer(citations=cites, answer=text, status="answered")


# The validator weaknesses found in the independent review: a genuine quote must not carry
# an unsupported paraphrase. Each falls back to showing the verified quotes.
@pytest.mark.parametrize(
    "text",
    [
        "Participants received 12 g per day for 5 weeks.",  # swapped quantities
        "Participants received 5 mg per day.",  # wrong unit
        "The supplement caused kidney damage.",  # new statement
        "Thirty participants received creatine.",  # number word not in the source
        "Participants received 5 g per day and all recovered.",  # added claim
        "The placebo group did not contain 20 participants.",  # negation
        "The placebo group contained six hundred participants.",
    ],
)
def test_unsupported_paraphrase_falls_back_to_quotes(text: str) -> None:
    a = check_answer(answer(text, Q1, Q2), SOURCES)
    assert a.status == "answered" and a.mode == "extractive"
    assert text not in a.answer
    assert "Participants received 5 g of creatine per day for 12 weeks." in a.answer


@pytest.mark.parametrize(
    "text",
    [
        "The authors reported that participants received 5 g of creatine per day for 12 weeks.",
        "The placebo group contained twenty participants.",
        "Participants received 5 grams of creatine per day for 12 weeks.",
    ],
)
def test_supported_paraphrase_is_kept(text: str) -> None:
    a = check_answer(answer(text, Q1, Q2), SOURCES)
    assert a.mode == "paraphrase" and a.answer == text


def test_invented_quote_is_rejected() -> None:
    a = check_answer(answer("Forty took part.", ("S2", "Forty participants took part")), SOURCES)
    assert a.status == "not_found" and a.answer == rag.NOT_FOUND
    assert a.rejected and not a.citations


def test_quote_from_wrong_source_is_rejected() -> None:
    a = check_answer(answer("x", ("S1", "The placebo group contained 20 participants")), SOURCES)
    assert a.status == "not_found"


def test_bibliographic_quotes_may_be_two_words() -> None:
    a = check_answer(
        answer("It was published in Nutrients.", ("[S1]", "Journal: Nutrients")), SOURCES
    )
    assert a.status == "answered" and a.citations[0]["section"] == "Bibliographic record"


def test_model_not_found_is_passed_through() -> None:
    a = check_answer(ModelAnswer(citations=[], answer="?", status="not_found"), SOURCES)
    assert a.status == "not_found" and a.answer == rag.NOT_FOUND


@pytest.mark.parametrize(
    "q",
    [
        "Does creatine work for building muscle?",
        "Does creatine improve strength?",
        "Is caffeine safe?",
        "Should I take beta-alanine before training?",
        "Which study is right about caffeine?",
        "What is the best protein powder?",
        "Can I take creatine with coffee?",
    ],
)
def test_efficacy_safety_and_advice_questions_are_out_of_scope(q: str) -> None:
    assert rag.out_of_scope(q)


@pytest.mark.parametrize(
    "q",
    [
        "How many participants completed the study?",
        "What dose did the authors recommend?",
        "Did the authors report side effects?",
        "Did creatine improve strength in this study?",
        "What did the authors conclude about safety?",
        "Is the study randomized?",
    ],
)
def test_factual_questions_are_in_scope(q: str) -> None:
    assert not rag.out_of_scope(q)


def test_out_of_scope_needs_no_model_call() -> None:
    a = rag.ask(None, "Does creatine work?", ["PMC1"])  # type: ignore[arg-type]
    assert a.status == "out_of_scope"


def test_ollama_down_is_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    def down(*_a: Any, **_k: Any) -> Any:
        raise httpx.ConnectError("refused")

    monkeypatch.setattr(rag, "gather_sources", down)
    a = rag.ask(None, "How many participants?", ["PMC1"])  # type: ignore[arg-type]
    assert a.status == "unavailable"


def test_sources_are_balanced_across_papers(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[list[str] | None, int]] = []
    embeds: list[str] = []

    class Hit:
        def __init__(self, p: str, i: int) -> None:
            self.pmcid, self.title, self.section_path, self.kind = p, "T", "Results", "body"
            self.chunk_id, self.text = i, f"text {p} {i}"

    def fake_search(_c: Any, _q: str, k: int, pmcids: list[str] | None, vector: Any) -> list[Hit]:
        calls.append((pmcids, k))
        return [Hit(pmcids[0] if pmcids else "?", i) for i in range(k)]

    def fake_embed(_m: str, texts: list[str]) -> list[list[float]]:
        embeds.extend(texts)
        return [[0.0]]

    class Conn:
        def execute(self, *_a: Any, **_k: Any) -> Any:
            class R:
                def mappings(self) -> list[dict[str, Any]]:
                    return []

            return R()

    monkeypatch.setattr(rag, "search", fake_search)
    monkeypatch.setattr(rag, "embed", fake_embed)
    src = rag.gather_sources(Conn(), "q", ["A", "B", "C"])  # type: ignore[arg-type]
    assert embeds == ["q"]  # one embedding for all papers
    assert calls == [(["A"], 2), (["B"], 2), (["C"], 2)]  # 8 // 3 = 2 per paper
    assert {s["pmcid"] for s in src} == {"A", "B", "C"}
    calls.clear()
    rag.gather_sources(Conn(), "q", ["A"])  # type: ignore[arg-type]
    assert calls == [(["A"], 4)]  # never more than 4 from one paper


# ------------------------------------------------------------------- evaluation scorer


@pytest.mark.parametrize(
    ("expected", "got", "ok"),
    [
        ("38", "Thirty-eight participants completed the study.", True),
        ("5 g/day for 12 weeks", "The authors gave 5 g a day for 12 weeks.", True),
        ("5 g/day for 12 weeks", "The authors gave 5 g of creatine over a 12-week period.", True),
        ("5 g/day for 12 weeks", "They gave 5 g/day.", False),
        ("5 g/day for 12 weeks", "Participants took 12 g/day for 5 weeks.", False),
        ("5 g/day", "Participants took 5 mg/day.", False),
        ("38", "38 people did not complete the study.", False),
        ("Six", "Six hundred participants took part.", False),
        ("Six", "Six participants took part.", True),
        ("Pharmaceutics", "It was published in Pharmaceutics.", True),
        ("Pharmaceutics", "It was published in Nutrients.", False),
    ],
)
def test_answer_scoring_rule(expected: str, got: str, ok: bool) -> None:
    from supsci.jobs.evaluate import answer_correct

    assert answer_correct(expected, got) is ok


def test_scorer_catches_reversed_groups() -> None:
    from supsci.jobs.evaluate import answer_correct

    exp = "2.81 kg (Prolibra) vs 1.62 kg (control)"
    groups = [["prolibra", "2.81"], ["control", "1.62"]]
    right = "Prolibra subjects lost 2.81 kg of fat and control subjects lost 1.62 kg."
    wrong = "Prolibra subjects lost 1.62 kg of fat and control subjects lost 2.81 kg."
    assert answer_correct(exp, right, groups)
    assert not answer_correct(exp, wrong, groups)
