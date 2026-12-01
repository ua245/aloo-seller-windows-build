from dataclasses import dataclass

import httpx

from .amazon import AmazonClient


@dataclass(frozen=True)
class AdsProfile:
    profile_id: str
    country_code: str
    currency_code: str


@dataclass(frozen=True)
class SponsoredCampaign:
    campaign_id: str
    name: str
    state: str
    budget: dict | None


class AdsClient(AmazonClient):
    def _base(self, marketplace: str) -> str:
        if marketplace == "uk":
            return "https://advertising-api-eu.amazon.com"
        if marketplace == "us":
            return "https://advertising-api.amazon.com"
        raise ValueError("unsupported ads marketplace")

    def _headers(self, profile_id: str | None = None) -> dict[str, str]:
        headers = {"Authorization": f"Bearer {self._token()}",
                   "Amazon-Advertising-API-ClientId": self._client_id}
        if profile_id:
            headers["Amazon-Advertising-API-Scope"] = profile_id
        return headers

    def list_profiles(self, marketplace: str) -> list[AdsProfile]:
        try:
            response = self.client.get(self._base(marketplace) + "/v2/profiles",
                                       headers=self._headers(), timeout=20)
        except httpx.HTTPError:
            raise RuntimeError("Amazon Ads profiles request failed") from None
        if response.status_code != 200:
            raise RuntimeError(f"Amazon Ads profiles HTTP {response.status_code}")
        code = "GB" if marketplace == "uk" else "US"
        return [AdsProfile(str(row["profileId"]), str(row.get("countryCode", "")),
                           str(row.get("currencyCode", "")))
                for row in response.json() if row.get("countryCode") == code and row.get("profileId")]

    def list_sp_campaigns(self, marketplace: str, profile_id: str) -> list[SponsoredCampaign]:
        if not profile_id:
            raise ValueError("advertising profile ID is required")
        headers = {**self._headers(profile_id), "Accept": "application/vnd.spCampaign.v3+json",
                   "Content-Type": "application/vnd.spCampaign.v3+json"}
        campaigns = []
        token = None
        for _ in range(100):
            payload = {"maxResults": 100}
            if token:
                payload["nextToken"] = token
            try:
                response = self.client.post(self._base(marketplace) + "/sp/campaigns/list",
                                            headers=headers, json=payload, timeout=20)
            except httpx.HTTPError:
                raise RuntimeError("Amazon Ads campaigns request failed") from None
            if response.status_code != 200:
                raise RuntimeError(f"Amazon Ads campaigns HTTP {response.status_code}")
            body = response.json()
            for item in body.get("campaigns") or []:
                budget = item.get("budget")
                if isinstance(budget, dict):
                    amount = budget.get("budget", budget.get("amount"))
                    budget = None if amount is None else {"amount": amount, "type": budget.get("budgetType")}
                campaigns.append(SponsoredCampaign(str(item.get("campaignId", "")),
                    str(item.get("name", "")), str(item.get("state", "")), budget))
            next_token = body.get("nextToken")
            if not next_token:
                return campaigns
            if next_token == token:
                raise RuntimeError("Amazon Ads pagination token repeated")
            token = next_token
        raise RuntimeError("Amazon Ads campaigns exceeded page limit")
