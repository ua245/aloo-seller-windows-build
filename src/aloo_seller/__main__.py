import argparse
import sys
from datetime import date
from pathlib import Path

from .finance import calculate_profit
from .imports import import_csv
from .models import MarketplaceProfile
from .store import Store


def ensure_profiles(store: Store) -> None:
    store.add_profile(MarketplaceProfile(id="uk", marketplace_id="A1F83G8C2ARO7P", currency="GBP", name="Amazon UK"))
    store.add_profile(MarketplaceProfile(id="us", marketplace_id="ATVPDKIKX0DER", currency="USD", name="Amazon US"))


def smoke(directory: Path) -> int:
    directory.mkdir(parents=True, exist_ok=True)
    store = Store(directory / "aloo-seller.db")
    ensure_profiles(store)
    fixtures = {
        "costs": "sku,received_at,quantity,unit_cost\nMUG,2026-11-01,2,5.00\nMUG,2026-11-10,2,7.00\n",
        "orders": "order_id,sku,ordered_at,quantity,item_revenue,shipping_revenue,amazon_fees,refunds\nA-1,MUG,2026-11-20,3,30.00,0.00,3.00,1.00\n",
        "expenses": "expense_id,incurred_at,amount,category,sku\nE-1,2026-11-21,2.00,photos,\n",
    }
    for kind, content in fixtures.items():
        path = directory / f"{kind}.csv"
        path.write_text(content, encoding="utf-8")
        import_csv(store, "uk", kind, path)
    report = calculate_profit(store, "uk", date(2026, 11, 1), date(2026, 11, 30))
    print(f"profit={report.net_profit}")
    return 0 if report.net_profit == 700 else 1


def gui_smoke(directory: Path) -> int:
    from PySide6.QtWidgets import QApplication
    from .ui import MainWindow

    app = QApplication.instance() or QApplication([])
    store = Store(directory / "aloo-seller.db")
    ensure_profiles(store)
    window = MainWindow(store)
    window.show()
    app.processEvents()
    window.close()
    app.processEvents()
    app.quit()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="Aloo Seller")
    parser.add_argument("--smoke", type=Path)
    parser.add_argument("--gui-smoke", type=Path)
    args = parser.parse_args(argv)
    if args.smoke:
        return smoke(args.smoke)
    if args.gui_smoke:
        return gui_smoke(args.gui_smoke)
    from PySide6.QtCore import QStandardPaths
    from PySide6.QtWidgets import QApplication
    from .ui import MainWindow

    app = QApplication(sys.argv)
    app.setApplicationName("Aloo Seller")
    data_dir = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation))
    store = Store(data_dir / "aloo-seller.db")
    ensure_profiles(store)
    window = MainWindow(store)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
