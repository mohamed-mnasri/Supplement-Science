"""Does the evidence apply to this product? (Feature 3, architecture 4.5). Rules, not the LLM.

v1 has two creatine rules; each returns a plain-language issue or nothing:
- Dose: most creatine trials use 3-5 g a day (or 20 g a day for a short loading phase). A
  product giving less than 3 g of creatine per serving is below what the studies tested.
- Form: almost all trials use creatine monohydrate. If the product uses another form and no
  supporting passage mentions that form, the support is for a different substance.
"""

import re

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


# --- Claim-stated specifics (verdict table v5) ---------------------------------------------
# A claim can assert more than the ingredient's general effect: a form ("creatine HCl"), a dose
# ("750 mg"), a magnitude ("2.3 kg in 12 weeks") or superiority over another form. Generic
# creatine evidence does not establish those, so they are checked separately.

FORMS = {
    "monohydrate": ("monohydrate", "anhydrous", "micronized", "creapure"),
    "hcl": ("hcl", "hydrochloride"),
    "nitrate": ("nitrate",),
    "ethyl ester": ("ethyl ester", "cee"),
    "buffered": ("buffered", "kre-alkalyn", "kre alkalyn", "alkaline"),
    "magnesium chelate": ("magnesium chelate", "chelate"),
    "citrate": ("citrate",),
    "malate": ("malate",),
    "pyruvate": ("pyruvate",),
    "gluconate": ("gluconate",),
}

FORM_NOT_ESTABLISHED = "FORM_NOT_ESTABLISHED"
DOSE_NOT_ESTABLISHED = "DOSE_NOT_ESTABLISHED"
NUMERIC_CLAIM_UNVERIFIED = "NUMERIC_CLAIM_UNVERIFIED"

_SUPERIORITY = re.compile(
    r"(better|more|superior|faster|greater|less|lower|fewer)\b[^.]{0,60}\bthan\b"
    r"|\b1/\d\b|fraction of the dose|than (regular|ordinary|standard) creatine",
    re.I,
)
_COMPARATIVE = re.compile(
    r"\b(increased|increases|greater|better|more|faster|superior|enhanced)\b", re.I
)
_FORM_WORDS = re.compile(
    r"monohydrate|hcl|hydrochloride|nitrate|ethyl ester|buffered|kre-?alkalyn|chelate|"
    r"(regular|ordinary|standard) creatine",
    re.I,
)
_MAGNITUDE = re.compile(r"\d+(\.\d+)?\s*(kg|kilograms?|lbs?|pounds|%|percent)\b", re.I)


def normalize_form(form: str | None) -> str | None:
    """Canonical creatine form, or None for marketing words ("Powerful Creatine")."""
    if not form:
        return None
    low = form.lower()
    for name, words in FORMS.items():
        if any(re.search(rf"(?<![a-z]){re.escape(w)}", low) for w in words):
            return name
    return None


def is_form_claim(
    text: str,
    claim_form: str | None,
    product_form: str | None,
    outcomes: list[str],
    comparator: str | None,
) -> bool:
    """Does the claim say one creatine form beats another (uptake, efficiency, dose)?"""
    names_form = bool(_FORM_WORDS.search(text)) or claim_form not in (None, "monohydrate")
    if _SUPERIORITY.search(text) and names_form:
        return True
    if comparator and re.search(r"creatine|monohydrate|regular|ordinary", comparator, re.I):
        return True
    form = claim_form or product_form
    return (
        form not in (None, "monohydrate")
        and "absorption" in outcomes
        and bool(_COMPARATIVE.search(text))
    )


def names_form(text: str, form: str | None) -> bool:
    """Does a finding name this specific form (not just "other forms")?"""
    if not form or form == "monohydrate":
        return False
    return any(re.search(rf"(?<![a-z]){re.escape(w)}", text.lower()) for w in FORMS[form])


def claim_specifics(claim: dict[str, object], text: str) -> list[str]:
    """Reason codes for what the claim itself asserts beyond the general effect."""
    codes: list[str] = []
    if normalize_form(str(claim.get("form") or "")) not in (None, "monohydrate"):
        codes.append(FORM_NOT_ESTABLISHED)
    amount, unit = claim.get("dose_amount"), str(claim.get("dose_unit") or "")
    if isinstance(amount, (int, float)) and unit in ("mg", "g"):
        mg = amount * (1000 if unit == "g" else 1)
        if mg < MIN_STUDIED_CREATINE_MG:
            codes.append(DOSE_NOT_ESTABLISHED)
    effect_size = str(claim.get("effect_size") or "")
    if _MAGNITUDE.search(effect_size) or _MAGNITUDE.search(text):
        codes.append(NUMERIC_CLAIM_UNVERIFIED)
    return codes
