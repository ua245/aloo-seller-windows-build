import httpx
import pytest

from aloo_seller.amazon import AmazonClient
from aloo_seller.models import MarketplaceProfile


@pytest.mark.parametrize("marketplace,host", [
    (MarketplaceProfile(id="uk", marketplace_id="A1F83G8C2ARO7P", currency="GBP", name="UK"), "sellingpartnerapi-eu.amazon.com"),
    (MarketplaceProfile(id="us", marketplace_id="ATVPDKIKX0DER", currency="USD", name="US"), "sellingpartnerapi-na.amazon.com"),
])
def test_catalog_search_uses_lwa_token_and_marketplace(marketplace, host):
    seen = []

    def handler(request):
        seen.append(request)
        if request.url.host == "api.amazon.com":
            assert b"grant_type=refresh_token" in request.read()
            return httpx.Response(200, json={"access_token": "access-token", "expires_in": 3600})
        return httpx.Response(200, json={"items": [{"asin": "B000000001", "summaries": [
            {"marketplaceId": marketplace.marketplace_id, "itemName": "Travel mug"}],
            "salesRanks": [{"marketplaceId": marketplace.marketplace_id, "displayGroupRanks": [{"rank": 123}]}]}]})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        amazon = AmazonClient(client, "client-id", "client-secret", "refresh-token")
        first = amazon.search_catalog(marketplace, "travel mug")
        amazon.search_catalog(marketplace, "coffee cup")

    assert len([request for request in seen if request.url.host == "api.amazon.com"]) == 1
    assert seen[1].url.host == host
    assert seen[1].url.params["marketplaceIds"] == marketplace.marketplace_id
    assert seen[1].headers["x-amz-access-token"] == "access-token"
    assert first[0].asin == "B000000001"
    assert first[0].title == "Travel mug"
    assert first[0].sales_rank == 123
    assert first[0].estimated_sales is None


def test_amazon_error_redacts_credentials():
    def handler(request):
        if request.url.host == "api.amazon.com":
            return httpx.Response(200, json={"access_token": "access-token", "expires_in": 3600})
        return httpx.Response(403, headers={"x-amzn-RequestId": "request-123"}, json={"errors": [{"message": "denied"}]})

    profile = MarketplaceProfile(id="uk", marketplace_id="A1F83G8C2ARO7P", currency="GBP", name="UK")
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(RuntimeError) as error:
            AmazonClient(client, "client-id", "client-secret", "refresh-token").search_catalog(profile, "mug")
    assert "403" in str(error.value)
    assert "request-123" in str(error.value)
    assert "client-secret" not in str(error.value)


def test_region_comes_from_marketplace_not_profile_name():
    hosts = []

    def handler(request):
        hosts.append(request.url.host)
        if request.url.host == "api.amazon.com":
            return httpx.Response(200, json={"access_token": "token", "expires_in": 3600})
        return httpx.Response(200, json={"items": []})

    profile = MarketplaceProfile(id="my-gb-account", marketplace_id="A1F83G8C2ARO7P", currency="GBP", name="GB")
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        AmazonClient(client, "id", "secret", "refresh").search_catalog(profile, "mug")
    assert hosts[-1] == "sellingpartnerapi-eu.amazon.com"

