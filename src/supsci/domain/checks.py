"""Guards on what the LLM writes: quotes must exist, numbers must come from the sources.

- `quote_found`: a quote the model gives as evidence must appear word for word in the passage
  (ignoring case, spacing and quote marks). Otherwise the label is thrown away: a stance with a
  made-up quote is worse than no stance.
- `unsupported_numbers`: every number in an explanation must appear in the claim, the label
  fields, the verdict counts or a cited quote. It catches invented figures ("improves strength
  by 40%"); it cannot catch a real number used in the wrong place.
"""

import re

_NUMBER = re.compile(r"\d+(?:[.,]\d+)?")
_QUOTES = str.maketrans({chr(0x2018): "'", chr(0x2019): "'", chr(0x201C): '"', chr(0x201D): '"'})


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.translate(_QUOTES)).strip().lower()


def quote_found(quote: str, passage: str, min_words: int = 4) -> bool:
    q = _norm(quote).strip(" .\"'")
    return len(q.split()) >= min_words and q in _norm(passage)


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
