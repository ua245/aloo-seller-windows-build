import httpx

from aloo_seller.ads_client import AdsClient


def test_ads_profiles_and_campaigns_use_region_scope_and_pagination():
    requests = []
    def handler(request):
        requests.append(request)
        if request.url.host == "api.amazon.com":
            return httpx.Response(200, json={"access_token": "access", "expires_in": 3600})
        if request.url.path == "/v2/profiles":
            return httpx.Response(200, json=[{"profileId": 123, "countryCode": "GB", "currencyCode": "GBP"}])
        assert request.headers["Amazon-Advertising-API-Scope"] == "123"
        if len([r for r in requests if r.url.path == "/sp/campaigns/list"]) == 1:
            return httpx.Response(200, json={"campaigns": [{"campaignId": "a", "name": "First"}], "nextToken": "page2"})
        return httpx.Response(200, json={"campaigns": [{"campaignId": "b", "name": "Second"}]})
    with httpx.Client(transport=httpx.MockTransport(handler)) as http:
        client = AdsClient(http, "client", "secret", "refresh")
        assert client.list_profiles("uk")[0].profile_id == "123"
        campaigns = client.list_sp_campaigns("uk", "123")
    assert [campaign.campaign_id for campaign in campaigns] == ["a", "b"]
    ads_requests = [r for r in requests if r.url.host.startswith("advertising-api")]
    assert all(r.url.host == "advertising-api-eu.amazon.com" for r in ads_requests)
    assert ads_requests[0].headers["Amazon-Advertising-API-ClientId"] == "client"
    assert ads_requests[-1].headers["Content-Type"] == "application/vnd.spCampaign.v3+json"


def test_ads_http_error_does_not_expose_credentials():
    def handler(request):
        if request.url.host == "api.amazon.com":
            return httpx.Response(200, json={"access_token": "access", "expires_in": 3600})
        return httpx.Response(403, text="secret-token-should-not-appear")
    with httpx.Client(transport=httpx.MockTransport(handler)) as http:
        client = AdsClient(http, "client", "secret", "refresh")
        try:
            client.list_profiles("us")
            assert False, "expected error"
        except RuntimeError as exc:
            assert "secret-token" not in str(exc)
            assert "403" in str(exc)
