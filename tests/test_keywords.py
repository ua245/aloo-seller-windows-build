from aloo_seller.keywords import analyze_coverage, normalize_phrase
from aloo_seller.models import MarketplaceProfile
from aloo_seller.store import Store


def test_normalization_and_phrase_coverage():
    assert normalize_phrase("  Café—MUGS  ") == "café mugs"
    report = analyze_coverage(
        title="Insulated travel mug", bullets=["Keeps drinks warm", "A travel mug for work"],
        description="Stainless steel cup", backend_terms="coffee tumbler",
        keywords=["travel mug", "mug", "coffee tumbler", "glass cup"],
    )
    assert report.hits["travel mug"] == ["title", "bullet 2"]
    assert report.hits["coffee tumbler"] == ["backend"]
    assert report.missing == ["glass cup"]
    assert report.repeated == ["travel mug", "mug"]


def test_listing_draft_revisions_are_marketplace_scoped(tmp_path):
    store = Store(tmp_path / "data.db")
    store.add_profile(MarketplaceProfile(id="uk", marketplace_id="A1F83G8C2ARO7P", currency="GBP", name="UK"))
    store.add_profile(MarketplaceProfile(id="us", marketplace_id="ATVPDKIKX0DER", currency="USD", name="US"))
    first = store.save_listing_draft("uk", "MUG", "First title", ["First bullet"], "Text", "coffee")
    second = store.save_listing_draft("uk", "MUG", "Updated title", ["New bullet"], "Text", "coffee")
    assert (first, second) == (1, 2)
    assert store.get_listing_draft("uk", "MUG")["title"] == "Updated title"
    assert store.get_listing_draft("uk", "MUG", revision=1)["title"] == "First title"
    assert store.get_listing_draft("us", "MUG") is None


def test_keyword_list_round_trip(tmp_path):
    store = Store(tmp_path / "data.db")
    store.add_profile(MarketplaceProfile(id="uk", marketplace_id="A1F83G8C2ARO7P", currency="GBP", name="UK"))
    store.save_keyword_list("uk", "mugs", ["travel mug", "coffee tumbler", "travel mug"])
    assert store.get_keyword_list("uk", "mugs") == ["travel mug", "coffee tumbler"]
