from supsci.llm.postprocess import clean_claim, split_form


def test_split_form_separates_base_and_form() -> None:
    assert split_form("creatine hcl") == ("creatine", "creatine hcl")
    assert split_form("Whey Protein Isolate") == ("whey protein", "Whey Protein Isolate")
    assert split_form("creatine") == ("creatine", None)


def test_unknown_substance_left_alone() -> None:
    assert split_form("digestive enzymes") == ("digestive enzymes", None)


def test_clean_claim_fills_form_only_when_empty() -> None:
    claim = {"ingredients": ["creatine monohydrate"], "form": None}
    assert clean_claim(claim) == {"ingredients": ["creatine"], "form": "creatine monohydrate"}
    kept = {"ingredients": ["creatine monohydrate"], "form": "micronised creatine"}
    assert clean_claim(kept)["form"] == "micronised creatine"


def test_clean_claim_dedupes_and_turns_empty_into_null() -> None:
    assert clean_claim({"ingredients": ["creatine", "creatine hcl"], "form": None}) == {
        "ingredients": ["creatine"],
        "form": "creatine hcl",
    }
    assert clean_claim({"ingredients": [], "form": None})["ingredients"] is None


def test_frequency_synonyms_become_daily() -> None:
    assert clean_claim({"ingredients": None, "frequency": "Per day"})["frequency"] == "daily"
    assert (
        clean_claim({"ingredients": None, "frequency": "per serving"})["frequency"] == "per serving"
    )
