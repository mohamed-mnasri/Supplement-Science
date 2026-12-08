import httpx

from supsci.sources.http import PoliteClient
from supsci.sources.pmc import PmcClient

LISTING = (
    "<ListBucketResult><Contents><Key>metadata/PMC7.1.json</Key></Contents>"
    "<Contents><Key>metadata/PMC7.2.json</Key></Contents></ListBucketResult>"
)


def cloud_handler(request: httpx.Request) -> httpx.Response:
    path = request.url.path
    if path == "/":
        return httpx.Response(200, text=LISTING)
    if path == "/metadata/PMC7.2.json":
        return httpx.Response(
            200,
            json={
                "pmcid": "PMC7",
                "version": 2,
                "xml_url": "s3://pmc-oa-opendata/PMC7.2/PMC7.2.xml?md5=x",
            },
        )
    if path == "/PMC7.2/PMC7.2.xml":
        return httpx.Response(200, text="<article/>")
    return httpx.Response(404)


def make(handler) -> PoliteClient:
    return PoliteClient("https://x.test", transport=httpx.MockTransport(handler), min_interval=0)


def test_metadata_picks_latest_version_and_fetches_xml() -> None:
    pmc = PmcClient(eutils=make(lambda r: httpx.Response(404)), cloud=make(cloud_handler))
    meta = pmc.metadata("PMC7")
    assert meta is not None and meta["version"] == 2
    assert pmc.jats_xml(meta) == "<article/>"


def test_metadata_missing_returns_none() -> None:
    empty = make(lambda r: httpx.Response(200, text="<ListBucketResult/>"))
    assert PmcClient(eutils=empty, cloud=empty).metadata("PMC9") is None


def test_search_pages_and_prefixes_pmc() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        start = int(request.url.params["retstart"])
        size = int(request.url.params["retmax"])
        ids = [str(i) for i in range(start, min(start + size, 5))]
        return httpx.Response(200, json={"esearchresult": {"idlist": ids}})

    pmc = PmcClient(eutils=make(handler), cloud=make(handler))
    assert list(pmc.search("q", limit=4, page_size=3)) == ["PMC0", "PMC1", "PMC2", "PMC3"]
