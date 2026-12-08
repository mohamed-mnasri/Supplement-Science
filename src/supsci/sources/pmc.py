"""Research articles: discovery with NCBI E-utilities, full text from the PMC Cloud Service.

E-utilities (docs/data/sources.md): no key needed at up to 3 requests/s, so requests are spaced
0.4 s apart. PMC Cloud (`pmc-oa-opendata` on AWS, public HTTPS): per-article metadata with
`license_code` and `is_retracted`, and the JATS XML full text. Only CC BY and CC0 articles are
stored (ADR-003).
"""

import re
from collections.abc import Iterator
from typing import Any

from supsci.sources.http import PoliteClient

EUTILS_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
PMC_CLOUD_URL = "https://pmc-oa-opendata.s3.amazonaws.com"
SOURCE_VERSION = "pmc-cloud-v1"
ALLOWED_LICENCES = {"CC BY", "CC0"}

CREATINE_QUERY = (
    "creatine[tiab] AND supplement*[tiab] AND (exercise[tiab] OR athletes[tiab] OR "
    '"resistance training"[tiab] OR performance[tiab] OR muscle[tiab] OR strength[tiab]) '
    'AND "cc by license"[filter]'
)

_KEY = re.compile(r"<Key>(metadata/PMC\d+\.(\d+)\.json)</Key>")


class PmcClient:
    def __init__(
        self, eutils: PoliteClient | None = None, cloud: PoliteClient | None = None
    ) -> None:
        self.eutils = eutils or PoliteClient(EUTILS_URL, min_interval=0.4)
        self.cloud = cloud or PoliteClient(PMC_CLOUD_URL, min_interval=0.1)

    @property
    def requests_made(self) -> int:
        return self.eutils.requests_made + self.cloud.requests_made

    @property
    def retries(self) -> int:
        return self.eutils.retries + self.cloud.retries

    def search(self, query: str, limit: int, page_size: int = 500) -> Iterator[str]:
        """PMCIDs ("PMC123") matching a PMC search, newest first, at most `limit`."""
        start = 0
        while start < limit:
            data = self.eutils.get_json(
                "/esearch.fcgi",
                {
                    "db": "pmc",
                    "term": query,
                    "retmode": "json",
                    "retstart": start,
                    "retmax": min(page_size, limit - start),
                },
            )
            ids = data["esearchresult"]["idlist"]
            if not ids:
                return
            for pmc_number in ids:
                yield f"PMC{pmc_number}"
            start += len(ids)

    def metadata(self, pmcid: str) -> dict[str, Any] | None:
        """Metadata of the latest version of an article, or None if PMC Cloud lacks it."""
        listing = self.cloud.get_text(
            "/", {"list-type": "2", "prefix": f"metadata/{pmcid}.", "max-keys": "20"}
        )
        keys = sorted(_KEY.findall(listing), key=lambda k: int(k[1]))
        if not keys:
            return None
        return self.cloud.get_json(f"/{keys[-1][0]}")

    def jats_xml(self, meta: dict[str, Any]) -> str:
        """Download the article's JATS XML from the s3:// URL given in its metadata."""
        url = str(meta["xml_url"]).split("?", 1)[0]
        return self.cloud.get_text("/" + url.removeprefix("s3://pmc-oa-opendata/"))
