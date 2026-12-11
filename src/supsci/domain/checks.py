"""Guards on what the LLM writes: quotes must exist, numbers must come from the sources.

- `quote_found`: a quote the model gives as evidence must appear word for word in the source
  passage (ignoring case, spacing, quote-mark and dash styles). A quote that fails is never shown.
- `unsupported_numbers`: every number in an answer must appear in a verified quote. It catches
  invented figures; it cannot catch a real number used in the wrong place.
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
