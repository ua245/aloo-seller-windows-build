from PySide6.QtWidgets import QApplication

from aloo_seller.models import MarketplaceProfile
from aloo_seller.store import Store
from aloo_seller.ui import MainWindow


class FakeVault:
    def __init__(self):
        self.values = {}

    def get(self, profile, field):
        return self.values.get((profile, field))

    def set(self, profile, field, value):
        self.values[(profile, field)] = value


def test_research_and_listing_workspace(tmp_path, monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    store = Store(tmp_path / "data.db")
    store.add_profile(MarketplaceProfile(id="uk", marketplace_id="A1F83G8C2ARO7P", currency="GBP", name="UK"))
    vault = FakeVault()
    window = MainWindow(store, vault=vault)
    window.show()

    window.research_nav.click()
    assert window.stack.currentIndex() == 1
    window.research_query.setText("travel mugs")
    window.web_search_button.click()
    assert "Tavily key" in window.research_status.text()

    window.keywords_nav.click()
    window.keyword_input.setPlainText("travel mug\ncoffee tumbler")
    window.listing_title.setText("Travel mug")
    window.analyze_button.click()
    assert "travel mug: title" in window.coverage_result.toPlainText()
    assert "coffee tumbler: missing" in window.coverage_result.toPlainText()

    window.listings_nav.click()
    window.listing_sku.setText("MUG")
    window.listing_title.setText("Travel mug")
    window.save_draft_button.click()
    assert store.get_listing_draft("uk", "MUG")["title"] == "Travel mug"

    window.settings_nav.click()
    window.tavily_key.setText("tvly-local")
    window.save_credentials_button.click()
    assert vault.get("uk", "tavily_api_key") == "tvly-local"
    window.ads_nav.click()
    window.ads_profiles_button.click()
    assert "Ads credentials" in window.ads_status.text()

    window.proposals_nav.click()
    assert window.stack.currentIndex() == 8
    window._propose_bid()
    assert "Fill every ad field" in window.proposal_status.text()
    window.ad_clicks.setText("20")
    window.ad_spend.setText("1000")
    window.ad_sales.setText("2000")
    window.ad_orders.setText("4")
    window.ad_bid.setText("100")
    window.ad_target_acos.setText("30")
    window.ad_min_clicks.setText("10")
    window.ad_step.setText("10")
    window.ad_min_bid.setText("50")
    window.ad_max_bid.setText("200")
    window._propose_bid()
    assert "Bid proposal" in window.proposal_result.toPlainText()
    assert "not applied to Amazon" in window.proposal_status.text()

    window.listings_nav.click()
    window.listing_sku.setText("MUG")
    window._load_listing_draft()
    assert window.listing_title.text() == "Travel mug"
    assert "Loaded revision" in window.draft_status.text()
    window.close()
