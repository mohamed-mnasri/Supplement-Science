"""Guards on what the LLM writes: quotes must exist, numbers must come from the sources.

- `quote_found`: a quote the model gives as evidence must appear word for word in the source
  passage (ignoring case, spacing, quote-mark and dash styles). A quote that fails is never shown.
- `unsupported_numbers`: numbers in a text that no source contains (kept for the screening
  explanations and tests).
- `unsupported_quantities` / `unsupported_words`: the answer-grounding rules of the paper
  assistant (see below).
"""

import re

_NUMBER = re.compile(r"\d+(?:[.,]\d+)?")
_QUOTES = str.maketrans(
    {
        chr(0x2018): "'",
        chr(0x2019): "'",
        chr(0x201C): '"',
        chr(0x201D): '"',
        # Hyphens and dashes: models often write U+2011 (non-breaking hyphen) for "-".
        chr(0x2010): "-",
        chr(0x2011): "-",
        chr(0x2012): "-",
        chr(0x2013): "-",
        chr(0x2014): "-",
        chr(0x00A0): " ",
    }
)


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.translate(_QUOTES)).strip().lower()


def quote_found(quote: str, passage: str, min_words: int = 4) -> bool:
    q = normalize(quote).strip(" .\"'")
    return len(q.split()) >= min_words and q in normalize(passage)


def _canonical(number: str) -> str:
    n = number.replace(",", ".")
    return n.rstrip("0").rstrip(".") if "." in n else n  # "6.50" -> "6.5", "40" stays


def numbers_in(text: str) -> set[str]:
    return {_canonical(n) for n in _NUMBER.findall(text)}


def unsupported_numbers(explanation: str, sources: list[str]) -> set[str]:
    allowed: set[str] = set()
    for source in sources:
        allowed |= numbers_in(source)
    return numbers_in(explanation) - allowed


def quote_segments_found(quote: str, passage: str, min_words: int = 4) -> bool:
    """A quote that skips words with "..." is valid when every piece appears in the passage,
    in order, and the longest piece has at least `min_words` words. Shown to readers with the
    ellipses kept, so nothing is presented as continuous text that is not."""
    pieces = [normalize(x).strip(" .\"'") for x in re.split(r"\.\.\.|\u2026", quote)]
    pieces = [x for x in pieces if x]
    if not pieces or max(len(x.split()) for x in pieces) < min_words:
        return False
    text, pos = normalize(passage), 0
    for piece in pieces:
        found = text.find(piece, pos)
        if found < 0:
            return False
        pos = found + len(piece)
    return True


# ------------------------------------------------------------------ answer grounding
#
# A paraphrased answer is shown only when everything in it can be traced to its verified
# quotes: every quantity (number + unit) and every content word. Anything else falls back to
# showing the verified quotes themselves. Deliberately simple and strict: it rejects some good
# paraphrases, never accepts an added number, unit, negation or new statement.

_ONES = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
    "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13,
    "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
    "nineteen": 19,
}  # fmt: skip
_TENS = {
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70,
    "eighty": 80, "ninety": 90,
}  # fmt: skip
_SCALES = {"hundred": 100, "thousand": 1000}
_NUMWORD = "|".join([*_ONES, *_TENS, *_SCALES])
_NUMBER_PHRASE = re.compile(rf"\b(?:{_NUMWORD})(?:[\s-]+(?:{_NUMWORD}))*\b", re.I)

UNITS = {
    "g": "g", "gram": "g", "grams": "g", "gr": "g",
    "mg": "mg", "milligram": "mg", "milligrams": "mg",
    "mcg": "mcg", "µg": "mcg", "μg": "mcg", "microgram": "mcg", "micrograms": "mcg",
    "kg": "kg", "kilogram": "kg", "kilograms": "kg",
    "ml": "ml", "milliliter": "ml", "milliliters": "ml", "millilitre": "ml", "millilitres": "ml",
    "l": "l", "liter": "l", "liters": "l", "litre": "l", "litres": "l",
    "%": "%", "percent": "%",
    "week": "week", "weeks": "week", "wk": "week", "wks": "week",
    "day": "day", "days": "day", "d": "day",
    "hour": "hour", "hours": "hour", "h": "hour", "hr": "hour", "hrs": "hour",
    "minute": "min", "minutes": "min", "min": "min", "mins": "min",
    "second": "s", "seconds": "s", "s": "s", "sec": "s",
    "month": "month", "months": "month", "year": "year", "years": "year", "y": "year",
    "kcal": "kcal", "iu": "iu", "mmol": "mmol",
}  # fmt: skip
_QTY = re.compile(r"(\d+(?:[.,]\d+)?)\s*(?:-\s*)?(%|[a-zµμ]+)?", re.I)


def _phrase_value(words: list[str]) -> int:
    total = current = 0
    for w in words:
        if w in _ONES:
            current += _ONES[w]
        elif w in _TENS:
            current += _TENS[w]
        elif w in _SCALES:
            current = max(current, 1) * _SCALES[w]
            if w == "thousand":
                total, current = total + current, 0
    return total + current


def digits(text: str) -> str:
    """'Thirty-eight' -> '38', 'six hundred' -> '600'; other text unchanged."""

    def repl(m: re.Match[str]) -> str:
        words = [w for w in re.split(r"[\s-]+", m.group(0).lower()) if w and w != "and"]
        return str(_phrase_value(words))

    return _NUMBER_PHRASE.sub(repl, text)


def quantities(text: str) -> list[tuple[str, str | None]]:
    """(number, unit) pairs in reading order; the unit is None when no known unit follows."""
    out: list[tuple[str, str | None]] = []
    for m in _QTY.finditer(normalize(digits(text))):
        unit = UNITS.get((m.group(2) or "").lower())
        out.append((_canonical(m.group(1)), unit))
    return out


def unsupported_quantities(answer: str, support: list[str]) -> set[str]:
    """Quantities in the answer that the support texts do not contain with the same unit.
    A bare number must appear in the support at all; '5 g' needs '5 g', not '5 mg'."""
    have: set[tuple[str, str | None]] = set()
    nums: set[str] = set()
    for s in support:
        for n, u in quantities(s):
            have.add((n, u))
            nums.add(n)
    missing: set[str] = set()
    for n, u in quantities(answer):
        if (u is None and n not in nums) or (u is not None and (n, u) not in have):
            missing.add(f"{n} {u}" if u else n)
    return missing


# Words an attributed paraphrase may add without new content.
_FRAME = """
    a an the and or of in on at to for from by with as was were is are be been being that
    this these those it its their they them there which who whom whose what when where while
    also both each per total respectively approximately about around overall authors author
    study studies paper article trial researchers investigators reported report reports
    stated states state found find described describe noted note showed show shows according
    used using use given received receive took take taken had has have did do does included
    include including consisted consist contained contain containing involved during over
    after before than then into out up
"""
FRAME_WORDS = set(_FRAME.split())
NEGATIONS = {"not", "no", "never", "without", "nor", "none", "neither", "cannot"}


def _stem(word: str) -> str:
    return word[:5]


def unsupported_words(answer: str, support: list[str]) -> set[str]:
    """Content words in the answer that do not occur (by 5-letter stem) in the support.
    Negations always count as content: 'did not complete' needs a negation in the source."""
    have = {_stem(w) for s in support for w in re.findall(r"[a-zβ]+", normalize(digits(s)))}
    missing: set[str] = set()
    for w in re.findall(r"[a-zβ]+", normalize(digits(answer))):
        if w in UNITS or (w in FRAME_WORDS and w not in NEGATIONS):
            continue
        if w in NEGATIONS:
            if not have & NEGATIONS:
                missing.add(w)
            continue
        if len(w) > 2 and _stem(w) not in have:
            missing.add(w)
    return missing
