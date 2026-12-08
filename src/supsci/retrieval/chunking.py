"""JATS-aware chunking (architecture 5.1).

Cuts a paper along its own structure: the abstract, each body section (with its heading path,
e.g. "Results > Strength"), and each table with its caption. A section longer than
`max_words` is split into overlapping windows on sentence boundaries, so no sentence is cut in
half. Reference lists, acknowledgements, funding and author notes are left out.

Sizes are in words (about 1.3 tokens each for English). The default, 300 words with 50 words of
overlap, was chosen by comparing 200/300/450 words (eval/data/chunk_sizes_m2.md); retrieval
measurements in M3 can change it.
"""

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass

CHUNKER_VERSION = "jats-v1"
SKIP_SECTIONS = re.compile(
    r"acknowledg|funding|conflict|competing interest|author contribution|data availability|"
    r"supplementary|abbreviation|ethics|declaration|consent",
    re.I,
)
_SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9(])")


@dataclass(frozen=True)
class Chunk:
    index: int
    kind: str  # "abstract", "section" or "table"
    section_path: str
    text: str

    @property
    def words(self) -> int:
        return len(self.text.split())


def _text(el: ET.Element) -> str:
    return re.sub(r"\s+", " ", "".join(el.itertext())).strip()


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def split_words(text: str, max_words: int, overlap: int) -> list[str]:
    """Split into windows of at most ~max_words, on sentence boundaries, with overlap."""
    sentences = [s for s in _SENTENCE.split(text) if s.strip()]
    windows: list[str] = []
    current: list[str] = []
    count = 0
    for sentence in sentences:
        n = len(sentence.split())
        if current and count + n > max_words:
            windows.append(" ".join(current))
            # carry the last sentences (up to `overlap` words) into the next window
            carry: list[str] = []
            carried = 0
            for prev in reversed(current):
                carried += len(prev.split())
                if carried > overlap:
                    break
                carry.insert(0, prev)
            current, count = carry, sum(len(c.split()) for c in carry)
        current.append(sentence)
        count += n
    if current:
        windows.append(" ".join(current))
    return windows


def _section_paragraphs(sec: ET.Element) -> list[str]:
    """Direct paragraphs and lists of a section (sub-sections are handled separately)."""
    return [_text(c) for c in sec if _local(c.tag) in {"p", "list", "disp-quote"} and _text(c)]


def chunk_jats(xml: str, max_words: int = 300, overlap: int = 50) -> list[Chunk]:
    root = ET.fromstring(xml)
    pieces: list[tuple[str, str, str]] = []

    front = root.find("front")
    if front is not None:
        for abstract in front.iter("abstract"):
            if abstract.get("abstract-type") in (None, "structured"):
                text = _text(abstract)
                if text:
                    pieces.append(("abstract", "Abstract", text))
                break

    def walk(sec: ET.Element, path: list[str]) -> None:
        title_el = sec.find("title")
        title = _text(title_el) if title_el is not None else ""
        if title and SKIP_SECTIONS.search(title):
            return
        here = [*path, title] if title else path
        paragraphs = _section_paragraphs(sec)
        if paragraphs:
            pieces.append(("section", " > ".join(here) or "Body", " ".join(paragraphs)))
        for child in sec:
            if _local(child.tag) == "sec":
                walk(child, here)

    body = root.find("body")
    if body is not None:
        loose = _section_paragraphs(body)
        if loose:
            pieces.append(("section", "Body", " ".join(loose)))
        for sec in body.findall("sec"):
            walk(sec, [])
        for table in body.iter("table-wrap"):
            label = table.find("label")
            caption = table.find("caption")
            head = " ".join(_text(x) for x in (label, caption) if x is not None)
            rows = [" | ".join(_text(cell) for cell in tr) for tr in table.iter("tr")]
            text = (head + "\n" + "\n".join(rows)).strip()
            if text:
                pieces.append(("table", head[:120] or "Table", text))

    chunks: list[Chunk] = []
    for kind, path, text in pieces:
        parts = [text] if kind == "table" else split_words(text, max_words, overlap)
        for part in parts:
            chunks.append(Chunk(len(chunks), kind, path, part))
    return chunks
