"""Web page routes that need no database."""

from fastapi.testclient import TestClient

from supsci.api.app import app

client = TestClient(app)


def test_home_page_has_claim_form() -> None:
    r = client.get("/")
    assert r.status_code == 200
    assert 'hx-post="/assess"' in r.text
    assert 'name="claim"' in r.text


def test_label_search_needs_two_characters() -> None:
    r = client.get("/labels", params={"q": "c"})
    assert r.status_code == 200
    assert "DSLD" not in r.text
