from supsci.retrieval.chunking import chunk_jats, split_words

XML = """<article><front><article-meta>
<abstract><p>Creatine helps. It is cheap.</p></abstract>
</article-meta></front><body>
<sec><title>Methods</title><p>We gave creatine to 20 people.</p>
  <sec><title>Training</title><p>They lifted weights.</p></sec></sec>
<sec><title>Acknowledgements</title><p>Thanks to everyone.</p></sec>
<sec><title>Results</title><p>Strength rose.</p>
  <table-wrap><label>Table 1</label><caption><p>Bench press</p></caption>
  <table><tr><td>Group</td><td>kg</td></tr><tr><td>Creatine</td><td>+5</td></tr></table>
  </table-wrap></sec>
</body></article>"""


def test_chunks_follow_sections_and_skip_acknowledgements() -> None:
    chunks = chunk_jats(XML)
    paths = [(c.kind, c.section_path) for c in chunks]
    assert paths[0] == ("abstract", "Abstract")
    assert ("section", "Methods") in paths
    assert ("section", "Methods > Training") in paths
    assert not any("Acknowledgements" in p for _, p in paths)
    table = next(c for c in chunks if c.kind == "table")
    assert "Table 1 Bench press" in table.text and "Creatine | +5" in table.text
    assert [c.index for c in chunks] == list(range(len(chunks)))


def test_long_text_splits_on_sentences_with_overlap() -> None:
    sentences = [f"Sentence number {i} has five words." for i in range(30)]  # 6 words each
    windows = split_words(" ".join(sentences), max_words=60, overlap=12)
    assert len(windows) > 1
    assert all(len(w.split()) <= 60 for w in windows)
    assert all(w.endswith(".") for w in windows)  # never cut inside a sentence
    first_end = windows[0].split(". ")[-1]
    assert first_end in windows[1]  # the last sentence is repeated as overlap
