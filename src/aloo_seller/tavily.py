from dataclasses import dataclass
from datetime import datetime, timezone

import httpx


@dataclass(frozen=True)
class ResearchLead:
    title: str
    url: str
    snippet: str
    query: str
    observed_at: datetime
    source: str = "tavily"


class TavilyResearch:
    def __init__(self, client: httpx.Client, api_key: str):
        if not api_key:
            raise ValueError("Tavily API key is required")
        self.client = client
        self.api_key = api_key

    def search(self, query: str, max_results: int = 10) -> list[ResearchLead]:
        query = query.strip()
        if not query:
            raise ValueError("search query is required")
        if not 1 <= max_results <= 20:
            raise ValueError("max_results must be 1 to 20")
        try:
            response = self.client.post("https://api.tavily.com/search",
                                        headers={"Authorization": f"Bearer {self.api_key}"},
                                        json={"query": query, "search_depth": "basic", "max_results": max_results,
                                              "include_answer": False, "include_raw_content": False, "include_images": False},
                                        timeout=20)
        except httpx.HTTPError as exc:
            raise RuntimeError("Tavily request failed") from None
        if response.status_code != 200:
            raise RuntimeError(f"Tavily request failed: HTTP {response.status_code}")
        observed_at = datetime.now(timezone.utc)
        return [ResearchLead(title=str(item.get("title", "")), url=str(item["url"]),
                             snippet=str(item.get("content", "")), query=query, observed_at=observed_at)
                for item in response.json().get("results", []) if item.get("url")]
