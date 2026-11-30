from datetime import date
from decimal import Decimal

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QComboBox, QFileDialog, QFrame, QHBoxLayout, QLabel, QMainWindow,
    QMessageBox, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout,
    QWidget,
)

from .finance import calculate_profit
from .imports import import_csv
from .store import Store


STYLE = """
QMainWindow, QWidget#root, QWidget#content { background: #F7F6F3; color: #282B29; font-family: 'Segoe UI'; font-size: 13px; }
QLabel { background: transparent; color: #282B29; font-family: 'Segoe UI'; font-size: 13px; }
QFrame#sidebar { background: #EEEDE9; border-right: 1px solid #DEDCD6; }
QLabel#brand { font-size: 20px; font-weight: 600; }
QLabel#page_title { font-size: 24px; font-weight: 600; }
QLabel#metric_value { font-size: 28px; font-weight: 600; }
QLabel#subtle { color: #68706C; }
QFrame#card { background: #FFFFFF; border: 1px solid #E4E2DC; border-radius: 12px; }
QPushButton { background: #FFFFFF; border: 1px solid #D9D7D0; border-radius: 8px; padding: 8px 12px; text-align: left; }
QPushButton:hover { background: #F2F1ED; }
QPushButton:focus { border: 2px solid #A74E12; }
QPushButton#primary { background: #A74E12; color: #FFFFFF; border-color: #A74E12; font-weight: 600; }
QPushButton#primary:hover { background: #8C3F0D; }
QComboBox { background: #FFFFFF; border: 1px solid #D9D7D0; border-radius: 8px; padding: 7px 10px; }
QTableWidget { background: #FFFFFF; gridline-color: #EAE8E3; border: 1px solid #E4E2DC; border-radius: 8px; selection-background-color: #EEE5DC; selection-color: #282B29; }
QHeaderView::section { background: #F2F1ED; color: #5C625F; padding: 8px; border: none; border-bottom: 1px solid #E4E2DC; }
"""


class _ImportSignals(QObject):
    finished = Signal(object)
    failed = Signal(str)


class _ImportJob(QRunnable):
    def __init__(self, store: Store, profile_id: str, kind: str, path: str):
        super().__init__()
        self.store, self.profile_id, self.kind, self.path = store, profile_id, kind, path
        self.signals = _ImportSignals()

    def run(self):
        try:
            self.signals.finished.emit(import_csv(self.store, self.profile_id, self.kind, self.path))
        except Exception as exc:
            self.signals.failed.emit(str(exc))


def _metric(label: str, value: str, detail: str) -> QFrame:
    card = QFrame()
    card.setObjectName("card")
    layout = QVBoxLayout(card)
    layout.setContentsMargins(20, 18, 20, 18)
    layout.setSpacing(8)
    title = QLabel(label)
    title.setObjectName("subtle")
    number = QLabel(value)
    number.setObjectName("metric_value")
    number.setFont(QFont("Segoe UI", 20))
    note = QLabel(detail)
    note.setObjectName("subtle")
    layout.addWidget(title)
    layout.addWidget(number)
    layout.addWidget(note)
    return card


class MainWindow(QMainWindow):
    def __init__(self, store: Store):
        super().__init__()
        self.store = store
        self.setWindowTitle("Aloo Seller")
        self.resize(1240, 780)
        self.setStyleSheet(STYLE)
        self.pool = QThreadPool.globalInstance()
        self._jobs = []
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        shell = QHBoxLayout(root)
        shell.setContentsMargins(0, 0, 0, 0)
        shell.setSpacing(0)

        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(248)
        nav = QVBoxLayout(sidebar)
        nav.setContentsMargins(20, 28, 20, 20)
        nav.setSpacing(12)
        brand = QLabel("Aloo Seller")
        brand.setObjectName("brand")
        nav.addWidget(brand)
        nav.addSpacing(20)
        nav.addWidget(QLabel("Marketplace"))
        self.profile = QComboBox()
        for item in store.list_profiles():
            self.profile.addItem(item.name, item.id)
        self.profile.currentIndexChanged.connect(self.refresh)
        nav.addWidget(self.profile)
        nav.addSpacing(24)
        nav.addWidget(QLabel("Workspace"))
        overview = QPushButton("Overview")
        overview.setEnabled(False)
        nav.addWidget(overview)
        self.import_button = QPushButton("Import CSV")
        self.import_button.setObjectName("import_button")
        self.import_button.clicked.connect(self.import_file)
        nav.addWidget(self.import_button)
        nav.addStretch()
        nav.addWidget(QLabel("Local data stays on this PC"))
        shell.addWidget(sidebar)

        content = QWidget()
        content.setObjectName("content")
        body = QVBoxLayout(content)
        body.setContentsMargins(32, 28, 32, 28)
        body.setSpacing(20)
        heading = QHBoxLayout()
        title = QLabel("Seller overview")
        title.setObjectName("page_title")
        heading.addWidget(title)
        heading.addStretch()
        self.period_label = QLabel("Current month")
        self.period_label.setObjectName("subtle")
        heading.addWidget(self.period_label)
        body.addLayout(heading)
        self.source_label = QLabel("Source: local imports · No live account connected")
        self.source_label.setObjectName("subtle")
        body.addWidget(self.source_label)
        self.metrics = QHBoxLayout()
        self.metrics.setSpacing(16)
        body.addLayout(self.metrics)
        section = QLabel("Orders")
        section.setObjectName("page_title")
        body.addWidget(section)
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["Date", "Order", "SKU", "Units", "Revenue", "Fees"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setAlternatingRowColors(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        body.addWidget(self.table, 1)
        self.empty_label = QLabel("No orders yet\n\nImport an orders CSV to see sales here")
        self.empty_label.setObjectName("empty_state")
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_label.setStyleSheet("color: #68706C; background: #FFFFFF; border: 1px solid #E4E2DC; border-radius: 12px;")
        body.addWidget(self.empty_label, 1)
        self.status = QLabel("Import orders, costs and expenses to calculate profit")
        self.status.setObjectName("subtle")
        body.addWidget(self.status)
        shell.addWidget(content, 1)
        self.refresh()

    def _money(self, amount: int | None) -> str:
        if amount is None:
            return "Unavailable"
        symbol = "£" if self.profile.currentData() == "uk" else "$"
        return f"{symbol}{Decimal(amount) / 100:,.2f}"

    def refresh(self):
        profile_id = self.profile.currentData()
        if not profile_id:
            return
        today = date.today()
        report = calculate_profit(self.store, profile_id, today.replace(day=1), today)
        while self.metrics.count():
            item = self.metrics.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        for label, value, note, stretch in (
            ("Revenue", self._money(report.revenue), "Imported orders", 2),
            ("Net profit", self._money(report.net_profit), "After known costs" if report.net_profit is not None else "COGS missing", 2),
            ("Amazon fees", self._money(report.fees), "Imported orders", 1),
            ("Units without cost", str(report.unpriced_units), "Review COGS batches", 1),
        ):
            self.metrics.addWidget(_metric(label, value, note), stretch)
        orders = self.store.list_orders(profile_id)
        self.table.setVisible(bool(orders))
        self.empty_label.setVisible(not orders)
        self.table.setRowCount(len(orders))
        for index, row in enumerate(orders):
            values = [row["ordered_at"], row["order_id"], row["sku"], str(row["quantity"]),
                      self._money(row["item_revenue"] + row["shipping_revenue"]), self._money(row["amazon_fees"])]
            for column, value in enumerate(values):
                cell = QTableWidgetItem(value)
                if column >= 3:
                    cell.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.table.setItem(index, column, cell)
        self.period_label.setText(today.strftime("%B %Y"))

    def import_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Import seller data", "", "CSV files (*.csv)")
        if not path:
            return
        kind, ok = __import__("PySide6.QtWidgets", fromlist=["QInputDialog"]).QInputDialog.getItem(
            self, "Import type", "Data in this file", ["orders", "costs", "expenses"], 0, False)
        if not ok:
            return
        self.import_button.setEnabled(False)
        self.status.setText("Importing…")
        job = _ImportJob(self.store, self.profile.currentData(), kind, path)
        self._jobs.append(job)
        job.signals.finished.connect(lambda result: self._import_finished(job, result))
        job.signals.failed.connect(lambda error: self._import_failed(job, error))
        self.pool.start(job)

    def _import_finished(self, job: _ImportJob, result):
        self._jobs.remove(job)
        self.import_button.setEnabled(True)
        if result.rejected:
            detail = "\n".join(f"Row {line}: {reason}" for line, reason in result.rejected[:10])
            QMessageBox.warning(self, "Import rejected", detail)
            self.status.setText(f"Rejected {len(result.rejected)} rows; no data changed")
        elif result.duplicate_file:
            self.status.setText("This file was already imported")
        else:
            self.status.setText(f"Imported {result.accepted} {job.kind} rows")
        self.refresh()

    def _import_failed(self, job: _ImportJob, error: str):
        self._jobs.remove(job)
        self.import_button.setEnabled(True)
        self.status.setText("Import failed")
        QMessageBox.warning(self, "Import failed", error)
