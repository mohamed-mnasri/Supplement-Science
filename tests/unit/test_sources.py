import httpx
import pytest

from supsci.sources.dsld import DsldClient, content_hash
from supsci.sources.http import PoliteClient


def make_client(handler, **kw) -> tuple[PoliteClient, list[float]]:
    sleeps: list[float] = []
    client = PoliteClient(
        "https://example.test",
        transport=httpx.MockTransport(handler),
        sleep=sleeps.append,
        min_interval=0,
        **kw,
    )
    return client, sleeps


def test_retries_temporary_errors_then_succeeds() -> None:
    calls = iter([503, 429, 200])

    def handler(request: httpx.Request) -> httpx.Response:
        code = next(calls)
        return httpx.Response(code, json={"ok": True} if code == 200 else {})

    client, sleeps = make_client(handler)
    assert client.get_json("/x") == {"ok": True}
    assert client.retries == 2
    assert 1.0 <= sleeps[0] <= 1.5 and 2.0 <= sleeps[1] <= 3.0  # backoff with jitter


def test_gives_up_after_max_attempts() -> None:
    client, _ = make_client(lambda r: httpx.Response(503), max_attempts=3)
    with pytest.raises(httpx.HTTPStatusError):
        client.get_json("/x")
    assert client.requests_made == 3


def test_client_error_is_not_retried() -> None:
    client, _ = make_client(lambda r: httpx.Response(404))
    with pytest.raises(httpx.HTTPStatusError):
        client.get_json("/x")
    assert client.requests_made == 1


def test_search_ids_pages_and_stops_at_limit() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        start = int(request.url.params["from"])
        size = int(request.url.params["size"])
        hits = [{"_id": str(i)} for i in range(start, min(start + size, 7))]
        return httpx.Response(200, json={"hits": hits, "stats": {"count": 7}})

    client, _ = make_client(handler)
    dsld = DsldClient(client)
    assert list(dsld.search_ids("creatine", limit=5, page_size=2)) == [0, 1, 2, 3, 4]
    assert list(dsld.search_ids("creatine", limit=50, page_size=3)) == list(range(7))


def test_content_hash_ignores_key_order_but_not_values() -> None:
    a = {"id": 1, "ingredients": [{"name": "Creatine", "amount": 5}]}
    b = {"ingredients": [{"amount": 5, "name": "Creatine"}], "id": 1}
    c = {"id": 1, "ingredients": [{"name": "Creatine", "amount": 6}]}
    assert content_hash(a) == content_hash(b)
    assert content_hash(a) != content_hash(c)


def test_429_slows_down_and_honours_retry_after() -> None:
    calls = iter([429, 200])

    def handler(request: httpx.Request) -> httpx.Response:
        code = next(calls)
        return httpx.Response(code, headers={"Retry-After": "7"}, json={})

    client, sleeps = make_client(handler)
    client.get_json("/x")
    assert client.min_interval == 1.0  # was 0, now spaced out for the rest of the run
    assert max(sleeps) >= 7  # the backoff wait respected Retry-After


def test_spacing_recovers_after_a_success_streak() -> None:
    client, _ = make_client(lambda r: httpx.Response(200, json={}))
    client.min_interval = 4.0  # as if a 429 had slowed us down
    for _ in range(40):
        client.get_json("/x")
    assert client.min_interval == 4.0 * 0.75 * 0.75


def test_label_no_longer_served_returns_none() -> None:
    client, _ = make_client(lambda r: httpx.Response(200, json=[]))
    assert DsldClient(client).get_label(1) is None
