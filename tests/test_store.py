from datetime import datetime, timezone

from aloo_seller.models import MarketplaceProfile, Product, Provenance
from aloo_seller.store import Store


def test_profiles_products_and_import_digests_persist(tmp_path):
    path = tmp_path / "seller.db"
    store = Store(path)
    uk = MarketplaceProfile(id="uk", marketplace_id="A1F83G8C2ARO7P", currency="GBP", name="UK")
    us = MarketplaceProfile(id="us", marketplace_id="ATVPDKIKX0DER", currency="USD", name="US")
    store.add_profile(uk)
    store.add_profile(us)
    product = Product(
        profile_id="uk", sku="SKU-1", asin="B000000001", title="Travel mug",
        provenance=Provenance(source="csv", observed_at=datetime(2026, 11, 30, tzinfo=timezone.utc), reference="products.csv"),
    )
    store.add_product(product)

    assert [p.id for p in store.list_profiles()] == ["uk", "us"]
    assert [p.sku for p in store.list_products("uk")] == ["SKU-1"]
    assert store.list_products("us") == []
    assert store.record_import("uk:orders:digest", "digest", "orders") is True
    assert store.record_import("uk:orders:digest", "digest", "orders") is False

    reopened = Store(path)
    assert reopened.list_products("uk")[0].provenance.reference == "products.csv"
    assert len(reopened.list_profiles()) == 2
