import time
from dataclasses import dataclass

import httpx

from .models import MarketplaceProfile


@dataclass(frozen=True)
class CatalogItem:
    asin: str
    title: str
    sales_rank: int | None
    marketplace_id: str
    estimated_sales: int | None = None


class AmazonClient:
    def __init__(self, client: httpx.Client, client_id: str, client_secret: str, refresh_token: str):
        if not all((client_id, client_secret, refresh_token)):
            raise ValueError("Amazon LWA credentials are incomplete")
        self.client = client
        self._client_id = client_id
        self._client_secret = client_secret
        self._refresh_token = refresh_token
        self._access_token: str | None = None
        self._expires_at = 0.0

    def _token(self) -> str:
        if self._access_token and time.monotonic() < self._expires_at:
            return self._access_token
        try:
            response = self.client.post("https://api.amazon.com/auth/o2/token", data={
                "grant_type": "refresh_token", "refresh_token": self._refresh_token,
                "client_id": self._client_id, "client_secret": self._client_secret,
            }, timeout=20)
        except httpx.HTTPError:
            raise RuntimeError("Amazon authorization request failed") from None
        if response.status_code != 200:
            raise RuntimeError(f"Amazon authorization failed: HTTP {response.status_code}")
        payload = response.json()
        token = payload.get("access_token")
        if not token:
            raise RuntimeError("Amazon authorization returned no access token")
        self._access_token = str(token)
        self._expires_at = time.monotonic() + max(0, int(payload.get("expires_in", 3600)) - 60)
        return self._access_token

    def search_catalog(self, profile: MarketplaceProfile, keywords: str) -> list[CatalogItem]:
        keywords = keywords.strip()
        if not keywords:
            raise ValueError("catalog keywords are required")
        host = "sellingpartnerapi-eu.amazon.com" if profile.marketplace_id == "A1F83G8C2ARO7P" else "sellingpartnerapi-na.amazon.com"
        url = f"https://{host}/catalog/2022-04-01/items"
        params = {"marketplaceIds": profile.marketplace_id, "keywords": keywords,
                  "includedData": "summaries,salesRanks,images"}
        for attempt in range(3):
            try:
                response = self.client.get(url, params=params, headers={"x-amz-access-token": self._token()}, timeout=20)
            except httpx.HTTPError:
                raise RuntimeError("Amazon Catalog request failed") from None
            if response.status_code not in (429, 500, 502, 503, 504) or attempt == 2:
                break
            time.sleep(0.2 * (attempt + 1))
        if response.status_code != 200:
            request_id = response.headers.get("x-amzn-RequestId", "unknown")
            raise RuntimeError(f"Amazon Catalog HTTP {response.status_code}; request ID {request_id}")
        items = []
        for raw in response.json().get("items", []):
            asin = raw.get("asin")
            if not asin:
                continue
            summaries = raw.get("summaries") or []
            summary = next((entry for entry in summaries if entry.get("marketplaceId") == profile.marketplace_id),
                           summaries[0] if summaries else {})
            ranks = raw.get("salesRanks") or []
            rank_group = next((entry for entry in ranks if entry.get("marketplaceId") == profile.marketplace_id),
                              ranks[0] if ranks else {})
            display_ranks = rank_group.get("displayGroupRanks") or []
            rank = display_ranks[0].get("rank") if display_ranks else None
            items.append(CatalogItem(asin=str(asin), title=str(summary.get("itemName", "")),
                                     sales_rank=int(rank) if rank is not None else None,
                                     marketplace_id=profile.marketplace_id))
        return items
