from PySide6.QtWidgets import QApplication

from aloo_seller.models import MarketplaceProfile
from aloo_seller.store import Store
from aloo_seller.ui import MainWindow


def test_inventory_and_alert_views_show_data_and_resolution(tmp_path, monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    store = Store(tmp_path / "data.db")
    store.add_profile(MarketplaceProfile(id="uk", marketplace_id="A1F83G8C2ARO7P", currency="GBP", name="UK"))
    window = MainWindow(store)
    window.show()
    window.inventory_nav.click()
    assert "No stock snapshot" in window.inventory_status.text()
    store.import_rows("uk", "stock", "digest", [{"sku": "MUG", "observed_at": "2026-11-30",
        "fulfillable": 40, "inbound": 10, "reserved": 3, "unfulfillable": 1}], "stock.csv", "2026-11-30")
    window.inventory_sku.setText("MUG")
    window.inventory_velocity.setText("5")
    window.inventory_lead.setText("6")
    window.inventory_safety.setText("8")
    window.calculate_forecast.click()
    assert "Reorder 20" in window.inventory_status.text()
    alert_id = store.record_alert("uk", "MUG", "status", "active", "suppressed", "2026-11-30", "SP-API", "listing-1")
    window.alerts_nav.click()
    assert window.alerts_table.rowCount() == 1
    window.alert_note.setText("Checked in Seller Central")
    window.resolve_alert_button.click()
    assert store.list_alerts("uk")[0]["status"] == "resolved"
    window.close()
