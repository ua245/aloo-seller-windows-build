from PySide6.QtWidgets import QApplication

from aloo_seller.models import MarketplaceProfile
from aloo_seller.store import Store
from aloo_seller.ui import MainWindow


def test_dashboard_has_source_labels_and_import_action(tmp_path, monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    store = Store(tmp_path / "data.db")
    store.add_profile(MarketplaceProfile(id="uk", marketplace_id="A1F83G8C2ARO7P", currency="GBP", name="UK"))
    window = MainWindow(store)
    assert window.windowTitle() == "Aloo Seller"
    assert window.findChild(type(window.import_button), "import_button").text() == "Import CSV"
    assert "Source: local imports" in window.source_label.text()
    assert window.empty_label.isVisible() is False  # window has not been shown yet
    window.show()
    app.processEvents()
    assert window.empty_label.isVisible()
    assert not window.table.isVisible()
    window.close()
