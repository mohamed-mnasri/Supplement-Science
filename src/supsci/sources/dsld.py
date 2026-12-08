"""NIH Dietary Supplement Label Database (DSLD) API v9 client (docs/data/sources.md).

CC0 data; rate limits are undocumented, so requests are spaced by PoliteClient. The `contacts`
field is personal data: it is stored only in the raw layer and never copied out of it.
"""

import hashlib
import json
from collections.abc import Iterator
from typing import Any

from supsci.sources.http import PoliteClient

BASE_URL = "https://api.ods.od.nih.gov/dsld/v9"
SOURCE_VERSION = "dsld-api-v9"


class DsldClient:
    def __init__(self, client: PoliteClient | None = None) -> None:
        self.http = client or PoliteClient(BASE_URL)

    def count(self, query: str) -> int:
        data = self.http.get_json("/search-filter", {"q": query, "size": 1, "from": 0})
        return int(data["stats"]["count"])

    def search_ids(self, query: str, limit: int, page_size: int = 100) -> Iterator[int]:
        """Label IDs for a search, best matches first, at most `limit`."""
        seen = 0
        start = 0
        while seen < limit:
            size = min(page_size, limit - seen)
            data = self.http.get_json("/search-filter", {"q": query, "size": size, "from": start})
            hits = data.get("hits") or []
            if not hits:
                return
            for hit in hits:
                yield int(hit["_id"])
                seen += 1
                if seen >= limit:
                    return
            start += len(hits)

    def get_label(self, dsld_id: int) -> dict[str, Any] | None:
        """The label JSON, or None when DSLD no longer serves it (the API answers [])."""
        label = self.http.get_json(f"/label/{dsld_id}")
        if label == []:
            return None
        if not isinstance(label, dict) or "id" not in label:
            raise ValueError(f"label {dsld_id}: unexpected response shape")
        return label  # type: ignore[return-value]


def content_hash(record: dict[str, Any]) -> str:
    """SHA-256 of the record as canonical JSON (sorted keys), so equal content = equal hash."""
    canonical = json.dumps(record, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
