"""Does the evidence apply to this product? (Feature 3, architecture 4.5). Rules, not the LLM.

v1 has two creatine rules; each returns a plain-language issue or nothing:
- Dose: most creatine trials use 3-5 g a day (or 20 g a day for a short loading phase). A
  product giving less than 3 g of creatine per serving is below what the studies tested.
- Form: almost all trials use creatine monohydrate. If the product uses another form and no
  supporting passage mentions that form, the support is for a different substance.
"""

MIN_STUDIED_CREATINE_MG = 3000.0
STUDIED_FORM = "creatine monohydrate"


def dose_issue(creatine_mg_per_serving: float | None) -> str | None:
    if creatine_mg_per_serving is None or creatine_mg_per_serving >= MIN_STUDIED_CREATINE_MG:
        return None
    return (
        f"{creatine_mg_per_serving:g} mg of creatine per serving is below the 3-5 g a day "
        "used in most studies"
    )


def form_issue(form: str | None, supporting_texts: list[str]) -> str | None:
    if not form or form.lower() == STUDIED_FORM:
        return None
    key = form.lower().replace("creatine", "").strip() or form.lower()
    if any(key in text.lower() for text in supporting_texts):
        return None
    return f"the supporting studies tested creatine monohydrate, not {form}"
