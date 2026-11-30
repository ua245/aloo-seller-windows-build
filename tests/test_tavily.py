import httpx
import pytest

from aloo_seller.models import MarketplaceProfile
from aloo_seller.store import Store
from aloo_seller.tavily import TavilyResearch


def test_tavily_results_keep_sources_and_query(tmp_path):
    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(200, json={"results": [
            {"title": "Steel mug", "url": "https://example.com/mug", "content": "A supplier listing", "score": 0.8},
        ]})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        leads = TavilyResearch(client, "tvly-secret").search("travel mug supplier", max_results=5)
    assert requests[0].url == "https://api.tavily.com/search"
    assert requests[0].headers["Authorization"] == "Bearer tvly-secret"
    assert requests[0].read().decode().find('"search_depth":"basic"') >= 0
    assert leads[0].url == "https://example.com/mug"
    assert leads[0].query == "travel mug supplier"
    assert leads[0].source == "tavily"

    store = Store(tmp_path / "data.db")
    store.add_profile(MarketplaceProfile(id="uk", marketplace_id="A1F83G8C2ARO7P", currency="GBP", name="UK"))
    store.save_research_leads("uk", leads)
    assert store.list_research_leads("uk")[0]["url"] == "https://example.com/mug"


def test_tavily_error_never_contains_api_key():
    def handler(request):
        return httpx.Response(429, json={"detail": {"error": "rate limited"}})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(RuntimeError) as error:
            TavilyResearch(client, "tvly-secret").search("mug")
    assert "tvly-secret" not in str(error.value)
    assert "429" in str(error.value)
