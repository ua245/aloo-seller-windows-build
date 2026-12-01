from datetime import date
from decimal import Decimal, InvalidOperation

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QComboBox, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QInputDialog, QLabel,
    QLineEdit, QMainWindow, QMessageBox, QPushButton, QScrollArea, QStackedWidget,
    QTableWidget, QTableWidgetItem, QTextEdit, QVBoxLayout, QWidget,
)

from .ads import AdObservation, AdRule, recommend_bid, recommend_target
from .amazon import AmazonClient
from .ads_client import AdsClient
from .finance import calculate_profit
from .exports import export_table
from .imports import import_csv
from .inventory import forecast_stock
from .keywords import analyze_coverage
from .repricing import RepriceInput, propose_price
from .store import Store
from .tavily import TavilyResearch
from .vault import CredentialVault
import httpx


STYLE = """
QMainWindow, QWidget#root, QWidget#content { background: #F7F6F3; color: #282B29; font-family: 'Segoe UI'; font-size: 13px; }
QLabel { background: transparent; color: #282B29; font-family: 'Segoe UI'; font-size: 13px; }
QFrame#sidebar { background: #EEEDE9; border-right: 1px solid #DEDCD6; }
QScrollArea#sidebar_scroll { background: #EEEDE9; border: none; }
QLabel#brand { font-size: 20px; font-weight: 600; }
QLabel#page_title { font-size: 24px; font-weight: 600; }
QLabel#metric_value { font-size: 28px; font-weight: 600; }
QLabel#subtle { color: #68706C; }
QFrame#card { background: #FFFFFF; border: 1px solid #E4E2DC; border-radius: 8px; }
QPushButton { background: #FFFFFF; border: 1px solid #D9D7D0; border-radius: 8px; padding: 8px 12px; text-align: left; }
QPushButton:hover { background: #F2F1ED; }
QPushButton:disabled { color: #9AA19D; background: #F2F1ED; }
QPushButton:focus { border: 2px solid #A74E12; }
QPushButton#nav { border: 1px solid transparent; background: transparent; }
QPushButton#nav:hover { background: #E4E2DC; border-color: #E4E2DC; }
QPushButton#nav_active { background: #FFFFFF; border: 1px solid #D9D7D0; font-weight: 600; }
QPushButton#primary { background: #A74E12; color: #FFFFFF; border-color: #A74E12; font-weight: 600; }
QPushButton#primary:hover { background: #8C3F0D; }
QPushButton#primary:disabled { background: #C9A48A; color: #FFFFFF; border-color: #C9A48A; }
QComboBox { background: #FFFFFF; border: 1px solid #D9D7D0; border-radius: 8px; padding: 7px 10px; }
QLineEdit, QTextEdit { background: #FFFFFF; border: 1px solid #D9D7D0; border-radius: 8px; padding: 8px; selection-background-color: #EAD7C7; }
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


class _ResearchJob(QRunnable):
    def __init__(self, provider: str, profile, credentials: dict, query: str):
        super().__init__()
        self.provider, self.profile, self.credentials, self.query = provider, profile, credentials, query
        self.signals = _ImportSignals()

    def run(self):
        try:
            with httpx.Client() as client:
                if self.provider == "web":
                    result = TavilyResearch(client, self.credentials["tavily_api_key"]).search(self.query)
                else:
                    adapter = AmazonClient(client, self.credentials["lwa_client_id"],
                                           self.credentials["lwa_client_secret"], self.credentials["lwa_refresh_token"])
                    result = adapter.search_catalog(self.profile, self.query)
            self.signals.finished.emit(result)
        except Exception as exc:
            self.signals.failed.emit(str(exc))


class _AdsJob(QRunnable):
    def __init__(self, marketplace: str, credentials: dict, profile_id: str | None):
        super().__init__()
        self.marketplace, self.credentials, self.profile_id = marketplace, credentials, profile_id
        self.signals = _ImportSignals()

    def run(self):
        try:
            with httpx.Client() as client:
                adapter = AdsClient(client, self.credentials["ads_client_id"],
                                    self.credentials["ads_client_secret"], self.credentials["ads_refresh_token"])
                result = (adapter.list_sp_campaigns(self.marketplace, self.profile_id)
                          if self.profile_id else adapter.list_profiles(self.marketplace))
            self.signals.finished.emit(result)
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
    def __init__(self, store: Store, vault=None):
        super().__init__()
        self.store = store
        self.vault = vault if vault is not None else CredentialVault()
        self.setWindowTitle("Aloo Seller")
        self.resize(1240, 780)
        self.setMinimumSize(960, 640)
        self.setStyleSheet(STYLE)
        self.pool = QThreadPool.globalInstance()
        self._jobs = []
        self._nav_buttons: dict[int, QPushButton] = {}
        self._busy = False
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
        nav.setSpacing(8)
        brand = QLabel("Aloo Seller")
        brand.setObjectName("brand")
        nav.addWidget(brand)
        tag = QLabel("Ledger · stockroom")
        tag.setObjectName("subtle")
        nav.addWidget(tag)
        nav.addSpacing(16)
        nav.addWidget(QLabel("Marketplace"))
        self.profile = QComboBox()
        for item in store.list_profiles():
            self.profile.addItem(item.name, item.id)
        self.profile.currentIndexChanged.connect(self.refresh)
        nav.addWidget(self.profile)
        nav.addSpacing(16)
        nav.addWidget(QLabel("Workspace"))
        self.overview_nav = self._nav_button("Overview", 0)
        nav.addWidget(self.overview_nav)
        self.research_nav = self._nav_button("Research", 1)
        nav.addWidget(self.research_nav)
        self.keywords_nav = self._nav_button("Keywords", 2)
        nav.addWidget(self.keywords_nav)
        self.listings_nav = self._nav_button("Listings", 3)
        nav.addWidget(self.listings_nav)
        self.inventory_nav = self._nav_button("Inventory", 5, on_show=self._refresh_inventory)
        nav.addWidget(self.inventory_nav)
        self.alerts_nav = self._nav_button("Alerts", 6, on_show=self._refresh_alerts)
        nav.addWidget(self.alerts_nav)
        self.ads_nav = self._nav_button("Ads", 7)
        nav.addWidget(self.ads_nav)
        self.proposals_nav = self._nav_button("Proposals", 8)
        nav.addWidget(self.proposals_nav)
        self.import_button = QPushButton("Import CSV")
        self.import_button.setObjectName("import_button")
        self.import_button.clicked.connect(self.import_file)
        nav.addWidget(self.import_button)
        self.export_button = QPushButton("Export CSV")
        self.export_button.clicked.connect(self.export_file)
        nav.addWidget(self.export_button)
        nav.addStretch()
        self.settings_nav = self._nav_button("Settings", 4)
        nav.addWidget(self.settings_nav)
        local_note = QLabel("Local data stays on this PC")
        local_note.setObjectName("subtle")
        local_note.setWordWrap(True)
        nav.addWidget(local_note)
        sidebar_scroll = QScrollArea()
        sidebar_scroll.setObjectName("sidebar_scroll")
        sidebar_scroll.setWidgetResizable(True)
        sidebar_scroll.setFixedWidth(248)
        sidebar_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        sidebar_scroll.setWidget(sidebar)
        shell.addWidget(sidebar_scroll)

        self.stack = QStackedWidget()
        shell.addWidget(self.stack, 1)
        content = QWidget()
        content.setObjectName("content")
        self.stack.addWidget(content)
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
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        body.addWidget(self.table, 1)
        self.empty_label = QLabel("No orders yet\n\nImport an orders CSV to see sales here")
        self.empty_label.setObjectName("empty_state")
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_label.setStyleSheet("color: #68706C; background: #FFFFFF; border: 1px solid #E4E2DC; border-radius: 8px;")
        body.addWidget(self.empty_label, 1)
        self.status = QLabel("Import orders, costs and expenses to calculate profit")
        self.status.setObjectName("subtle")
        body.addWidget(self.status)
        self._build_research_page()
        self._build_keywords_page()
        self._build_listings_page()
        self._build_settings_page()
        self._build_inventory_page()
        self._build_alerts_page()
        self._build_ads_page()
        self._build_proposals_page()
        self._show_page(0)
        self.refresh()

    def _nav_button(self, label: str, index: int, on_show=None) -> QPushButton:
        button = QPushButton(label)
        button.setObjectName("nav")
        button.clicked.connect(lambda checked=False, i=index, cb=on_show: self._show_page(i, cb))
        self._nav_buttons[index] = button
        return button

    def _show_page(self, index: int, on_show=None):
        if on_show:
            on_show()
        self.stack.setCurrentIndex(index)
        for page_index, button in self._nav_buttons.items():
            button.setObjectName("nav_active" if page_index == index else "nav")
            button.style().unpolish(button)
            button.style().polish(button)

    def _drop_job(self, job):
        try:
            self._jobs.remove(job)
        except ValueError:
            pass

    def _set_network_busy(self, busy: bool):
        self._busy = busy
        for button in (self.amazon_search_button, self.web_search_button,
                       self.ads_profiles_button, self.ads_campaigns_button, self.import_button):
            button.setEnabled(not busy)

    def _new_page(self, title: str) -> tuple[QWidget, QVBoxLayout]:
        page = QWidget()
        page.setObjectName("content")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(16)
        heading = QLabel(title)
        heading.setObjectName("page_title")
        layout.addWidget(heading)
        self.stack.addWidget(page)
        return page, layout

    def _build_research_page(self):
        _, layout = self._new_page("Product research")
        subtitle = QLabel("Amazon catalog facts and sourced web leads. Sales estimates need a licensed dataset")
        subtitle.setObjectName("subtle")
        layout.addWidget(subtitle)
        row = QHBoxLayout()
        row.setSpacing(12)
        self.research_query = QLineEdit()
        self.research_query.setPlaceholderText("Product or supplier query")
        row.addWidget(self.research_query, 1)
        self.amazon_search_button = QPushButton("Search Amazon catalog")
        self.amazon_search_button.clicked.connect(lambda: self._start_research("amazon"))
        row.addWidget(self.amazon_search_button)
        self.web_search_button = QPushButton("Search web")
        self.web_search_button.clicked.connect(lambda: self._start_research("web"))
        row.addWidget(self.web_search_button)
        layout.addLayout(row)
        self.research_status = QLabel("Choose a source and enter a query")
        self.research_status.setObjectName("subtle")
        layout.addWidget(self.research_status)
        self.research_table = QTableWidget(0, 3)
        self.research_table.setHorizontalHeaderLabels(["Source", "Product or page", "ASIN or URL"])
        self.research_table.horizontalHeader().setStretchLastSection(True)
        self.research_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self.research_table, 1)

    def _build_keywords_page(self):
        _, layout = self._new_page("Keyword coverage")
        subtitle = QLabel("Compare phrases with the current listing draft. Edit listing text under Listings")
        subtitle.setObjectName("subtle")
        layout.addWidget(subtitle)
        layout.addWidget(QLabel("Target phrases, one per line"))
        self.keyword_input = QTextEdit()
        self.keyword_input.setPlaceholderText("travel mug\ncoffee tumbler")
        self.keyword_input.setFixedHeight(136)
        layout.addWidget(self.keyword_input)
        self.analyze_button = QPushButton("Analyze coverage")
        self.analyze_button.clicked.connect(self.analyze_keywords)
        layout.addWidget(self.analyze_button)
        self.coverage_result = QTextEdit()
        self.coverage_result.setReadOnly(True)
        self.coverage_result.setPlaceholderText("Coverage will appear here")
        layout.addWidget(self.coverage_result, 1)

    def _build_listings_page(self):
        _, layout = self._new_page("Listing drafts")
        subtitle = QLabel("Local drafts with revision history. No content is published to Amazon from this screen")
        subtitle.setObjectName("subtle")
        layout.addWidget(subtitle)
        layout.addWidget(QLabel("Seller SKU"))
        self.listing_sku = QLineEdit()
        self.listing_sku.editingFinished.connect(self._load_listing_draft)
        layout.addWidget(self.listing_sku)
        layout.addWidget(QLabel("Title"))
        self.listing_title = QLineEdit()
        layout.addWidget(self.listing_title)
        layout.addWidget(QLabel("Bullets, one per line"))
        self.listing_bullets = QTextEdit()
        self.listing_bullets.setFixedHeight(120)
        layout.addWidget(self.listing_bullets)
        layout.addWidget(QLabel("Description"))
        self.listing_description = QTextEdit()
        self.listing_description.setFixedHeight(120)
        layout.addWidget(self.listing_description)
        layout.addWidget(QLabel("Backend search terms"))
        self.listing_backend = QLineEdit()
        layout.addWidget(self.listing_backend)
        self.save_draft_button = QPushButton("Save draft")
        self.save_draft_button.clicked.connect(self.save_draft)
        layout.addWidget(self.save_draft_button)
        self.draft_status = QLabel("No draft saved in this session")
        self.draft_status.setObjectName("subtle")
        layout.addWidget(self.draft_status)
        layout.addStretch()

    def _build_settings_page(self):
        _, layout = self._new_page("Connections")
        subtitle = QLabel("Credentials stay in the OS credential store for the selected marketplace. Values are never shown again after save")
        subtitle.setObjectName("subtle")
        subtitle.setWordWrap(True)
        layout.addWidget(subtitle)
        self._credential_inputs = {}
        fields = (
            ("Amazon LWA client ID", "lwa_client_id", False),
            ("Amazon LWA client secret", "lwa_client_secret", True),
            ("Amazon refresh token", "lwa_refresh_token", True),
            ("Seller ID", "seller_id", False),
            ("Tavily API key", "tavily_api_key", True),
            ("Amazon Ads client ID", "ads_client_id", False),
            ("Amazon Ads client secret", "ads_client_secret", True),
            ("Amazon Ads refresh token", "ads_refresh_token", True),
        )
        for label, field, secret in fields:
            layout.addWidget(QLabel(label))
            control = QLineEdit()
            control.setPlaceholderText("Leave blank to keep saved value")
            if secret:
                control.setEchoMode(QLineEdit.EchoMode.Password)
            self._credential_inputs[field] = control
            layout.addWidget(control)
        self.tavily_key = self._credential_inputs["tavily_api_key"]
        self.save_credentials_button = QPushButton("Save credentials")
        self.save_credentials_button.clicked.connect(self.save_credentials)
        layout.addWidget(self.save_credentials_button)
        self.connection_status = QLabel("No credential values are displayed after saving")
        self.connection_status.setObjectName("subtle")
        layout.addWidget(self.connection_status)
        layout.addStretch()

    def _build_ads_page(self):
        _, layout = self._new_page("Advertising")
        subtitle = QLabel("Read-only Amazon Ads profiles and Sponsored Products campaigns")
        subtitle.setObjectName("subtle")
        layout.addWidget(subtitle)
        row = QHBoxLayout()
        self.ads_profiles_button = QPushButton("Find Ads profiles")
        self.ads_profiles_button.clicked.connect(lambda: self._start_ads(False))
        row.addWidget(self.ads_profiles_button)
        self.ads_profile_id = QLineEdit()
        self.ads_profile_id.setPlaceholderText("Ads profile ID")
        row.addWidget(self.ads_profile_id, 1)
        self.ads_campaigns_button = QPushButton("Load Sponsored campaigns")
        self.ads_campaigns_button.clicked.connect(lambda: self._start_ads(True))
        row.addWidget(self.ads_campaigns_button)
        layout.addLayout(row)
        self.ads_status = QLabel("Add Ads credentials in Settings, then find a profile")
        self.ads_status.setObjectName("subtle")
        layout.addWidget(self.ads_status)
        self.ads_table = QTableWidget(0, 4)
        self.ads_table.setHorizontalHeaderLabels(["ID", "Name or country", "State or currency", "Budget"])
        self.ads_table.horizontalHeader().setStretchLastSection(True)
        self.ads_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.ads_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.ads_table.cellClicked.connect(self._ads_row_clicked)
        self._ads_rows_are_profiles = False
        layout.addWidget(self.ads_table, 1)

    def _ads_row_clicked(self, row: int, _column: int):
        item = self.ads_table.item(row, 0)
        if not (item and item.text().strip()):
            return
        if not self._ads_rows_are_profiles:
            self.ads_status.setText("Campaign row selected · enter a profile ID above to reload")
            return
        self.ads_profile_id.setText(item.text().strip())
        self.ads_status.setText(f"Selected profile {item.text().strip()} · Load campaigns when ready")

    def _start_ads(self, campaigns: bool):
        if self._busy:
            return
        profile = self.profile.currentData()
        if not profile:
            self.ads_status.setText("Select a marketplace profile")
            return
        required = ("ads_client_id", "ads_client_secret", "ads_refresh_token")
        try:
            credentials = {field: self.vault.get(profile, field) for field in required}
        except Exception:
            self.ads_status.setText("Credential store unavailable")
            return
        if any(not value for value in credentials.values()):
            self.ads_status.setText("Ads credentials missing. Add them in Settings")
            return
        profile_id = self.ads_profile_id.text().strip() if campaigns else None
        if campaigns and not profile_id:
            self.ads_status.setText("Enter an Ads profile ID or click a profile row")
            return
        job = _AdsJob(profile, credentials, profile_id)
        self._jobs.append(job)
        self._set_network_busy(True)
        self.ads_status.setText("Loading Amazon Ads data…")
        job.signals.finished.connect(lambda result, j=job: self._ads_finished(j, result))
        job.signals.failed.connect(lambda error, j=job: self._ads_failed(j, error))
        self.pool.start(job)

    def _ads_finished(self, job: _AdsJob, results):
        self._drop_job(job)
        self._set_network_busy(False)
        self._ads_rows_are_profiles = not bool(job.profile_id)
        self.ads_table.setRowCount(len(results))
        for index, item in enumerate(results):
            if job.profile_id:
                budget = ""
                if isinstance(item.budget, dict) and item.budget.get("amount") is not None:
                    budget = f"{item.budget['amount']} {item.budget.get('type') or ''}".strip()
                values = [item.campaign_id, item.name, item.state, budget]
            else:
                values = [item.profile_id, item.country_code, item.currency_code, ""]
            for column, value in enumerate(values):
                self.ads_table.setItem(index, column, QTableWidgetItem(value))
        kind = "campaigns" if job.profile_id else "profiles"
        self.ads_status.setText(f"{len(results)} {kind} · Amazon Ads API" if results else f"No {kind} returned")

    def _ads_failed(self, job: _AdsJob, error: str):
        self._drop_job(job)
        self._set_network_busy(False)
        self.ads_status.setText(error)

    def _build_proposals_page(self):
        _, layout = self._new_page("Local proposals")
        note = QLabel("Review-only bid and price proposals from sourced observations. Nothing is sent to Amazon. Money fields use minor units (pence/cents)")
        note.setObjectName("subtle")
        note.setWordWrap(True)
        layout.addWidget(note)
        layout.addWidget(QLabel("Ad observation"))
        ad_grid = QGridLayout()
        ad_grid.setHorizontalSpacing(8)
        ad_grid.setVerticalSpacing(8)
        self.ad_clicks = QLineEdit(); self.ad_clicks.setPlaceholderText("Clicks")
        self.ad_spend = QLineEdit(); self.ad_spend.setPlaceholderText("Spend")
        self.ad_sales = QLineEdit(); self.ad_sales.setPlaceholderText("Attributed sales")
        self.ad_orders = QLineEdit(); self.ad_orders.setPlaceholderText("Orders")
        self.ad_bid = QLineEdit(); self.ad_bid.setPlaceholderText("Current bid")
        for column, field in enumerate((self.ad_clicks, self.ad_spend, self.ad_sales, self.ad_orders, self.ad_bid)):
            ad_grid.addWidget(field, 0, column)
        self.ad_target_acos = QLineEdit(); self.ad_target_acos.setPlaceholderText("Target ACoS %")
        self.ad_min_clicks = QLineEdit(); self.ad_min_clicks.setPlaceholderText("Min clicks")
        self.ad_step = QLineEdit(); self.ad_step.setPlaceholderText("Step %")
        self.ad_min_bid = QLineEdit(); self.ad_min_bid.setPlaceholderText("Min bid")
        self.ad_max_bid = QLineEdit(); self.ad_max_bid.setPlaceholderText("Max bid")
        for column, field in enumerate((self.ad_target_acos, self.ad_min_clicks, self.ad_step, self.ad_min_bid, self.ad_max_bid)):
            ad_grid.addWidget(field, 1, column)
        layout.addLayout(ad_grid)
        ad_actions = QHBoxLayout()
        bid_button = QPushButton("Propose bid")
        bid_button.setObjectName("primary")
        bid_button.clicked.connect(self._propose_bid)
        ad_actions.addWidget(bid_button)
        target_button = QPushButton("Propose target action")
        target_button.clicked.connect(self._propose_target)
        ad_actions.addWidget(target_button)
        ad_actions.addStretch()
        layout.addLayout(ad_actions)
        layout.addWidget(QLabel("Competing offer"))
        price_grid = QGridLayout()
        price_grid.setHorizontalSpacing(8)
        price_grid.setVerticalSpacing(8)
        self.price_current = QLineEdit(); self.price_current.setPlaceholderText("Current price")
        self.price_competitor = QLineEdit(); self.price_competitor.setPlaceholderText("Competitor price")
        self.price_cost = QLineEdit(); self.price_cost.setPlaceholderText("Unit cost")
        self.price_fees = QLineEdit(); self.price_fees.setPlaceholderText("Fixed fees")
        self.price_referral = QLineEdit(); self.price_referral.setPlaceholderText("Referral %")
        self.price_margin = QLineEdit(); self.price_margin.setPlaceholderText("Min margin %")
        self.price_min = QLineEdit(); self.price_min.setPlaceholderText("Seller min")
        self.price_max = QLineEdit(); self.price_max.setPlaceholderText("Seller max")
        self.price_observed = QLineEdit(); self.price_observed.setPlaceholderText("Observed YYYY-MM-DD")
        fields = (self.price_current, self.price_competitor, self.price_cost, self.price_fees,
                  self.price_referral, self.price_margin, self.price_min, self.price_max, self.price_observed)
        for index, field in enumerate(fields):
            price_grid.addWidget(field, index // 3, index % 3)
        layout.addLayout(price_grid)
        price_button = QPushButton("Propose price")
        price_button.setObjectName("primary")
        price_button.clicked.connect(self._propose_price)
        layout.addWidget(price_button)
        self.proposal_result = QTextEdit()
        self.proposal_result.setReadOnly(True)
        self.proposal_result.setPlaceholderText("Proposal status, action, and reason appear here")
        layout.addWidget(self.proposal_result, 1)
        self.proposal_status = QLabel("Enter sourced observations to generate a review proposal")
        self.proposal_status.setObjectName("subtle")
        self.proposal_status.setWordWrap(True)
        layout.addWidget(self.proposal_status)

    def _ad_observation_and_rule(self):
        blanks = [name for name, field in (
            ("clicks", self.ad_clicks), ("spend", self.ad_spend), ("sales", self.ad_sales),
            ("orders", self.ad_orders), ("bid", self.ad_bid), ("target ACoS", self.ad_target_acos),
            ("min clicks", self.ad_min_clicks), ("step", self.ad_step),
            ("min bid", self.ad_min_bid), ("max bid", self.ad_max_bid)) if not field.text().strip()]
        if blanks:
            raise ValueError("Fill every ad field: " + ", ".join(blanks))
        observation = AdObservation(
            clicks=int(self.ad_clicks.text()), spend=int(self.ad_spend.text()),
            sales=int(self.ad_sales.text()), orders=int(self.ad_orders.text()),
            bid=int(self.ad_bid.text()))
        rule = AdRule(
            target_acos_percent=Decimal(self.ad_target_acos.text()),
            min_clicks=int(self.ad_min_clicks.text()),
            step_percent=Decimal(self.ad_step.text()),
            min_bid=int(self.ad_min_bid.text()), max_bid=int(self.ad_max_bid.text()))
        return observation, rule

    def _propose_bid(self):
        try:
            proposal = recommend_bid(*self._ad_observation_and_rule())
        except (InvalidOperation, ValueError, TypeError) as exc:
            self.proposal_status.setText(str(exc))
            return
        self.proposal_result.setPlainText(
            f"Bid proposal\nStatus: {proposal.status}\nAction: {proposal.action}\n"
            f"Proposed bid: {proposal.proposed_bid}\nReason: {proposal.reason}")
        self.proposal_status.setText("Local bid proposal · not applied to Amazon")

    def _propose_target(self):
        try:
            proposal = recommend_target(*self._ad_observation_and_rule())
        except (InvalidOperation, ValueError, TypeError) as exc:
            self.proposal_status.setText(str(exc))
            return
        self.proposal_result.setPlainText(
            f"Target proposal\nStatus: {proposal.status}\nAction: {proposal.action}\n"
            f"Reason: {proposal.reason}")
        self.proposal_status.setText("Local target proposal · not applied to Amazon")

    def _propose_price(self):
        try:
            competitor = self.price_competitor.text().strip()
            inputs = RepriceInput(
                current_price=int(self.price_current.text()),
                competitor_price=None if not competitor else int(competitor),
                unit_cost=int(self.price_cost.text()),
                fixed_fees=int(self.price_fees.text()),
                referral_fee_percent=Decimal(self.price_referral.text()),
                min_margin_percent=Decimal(self.price_margin.text()),
                seller_min=int(self.price_min.text()),
                seller_max=int(self.price_max.text()),
                observed_at=date.fromisoformat(self.price_observed.text().strip() or date.today().isoformat()))
            proposal = propose_price(inputs, as_of=date.today())
        except (InvalidOperation, ValueError, TypeError) as exc:
            self.proposal_status.setText(str(exc) or "Check price inputs")
            return
        self.proposal_result.setPlainText(
            f"Price proposal\nStatus: {proposal.status}\nProposed price: {proposal.proposed_price}\n"
            f"Floor: {proposal.floor_price}\nReason: {proposal.reason}")
        self.proposal_status.setText("Local price proposal · not applied to Amazon")

    def _load_listing_draft(self):
        sku = self.listing_sku.text().strip()
        profile_id = self.profile.currentData()
        if not sku or not profile_id:
            return
        draft = self.store.get_listing_draft(profile_id, sku)
        if not draft:
            return
        self.listing_title.setText(draft["title"])
        self.listing_bullets.setPlainText("\n".join(draft.get("bullets") or []))
        self.listing_description.setPlainText(draft.get("description") or "")
        self.listing_backend.setText(draft.get("backend_terms") or "")
        self.draft_status.setText(f"Loaded revision {draft['revision']} for {sku}")

    def _build_inventory_page(self):
        _, layout = self._new_page("Inventory")
        note = QLabel("Imported stock by marketplace. Forecast uses your daily units and lead time")
        note.setObjectName("subtle")
        layout.addWidget(note)
        self.inventory_table = QTableWidget(0, 6)
        self.inventory_table.setHorizontalHeaderLabels(["Observed", "SKU", "Fulfillable", "Inbound", "Reserved", "Unfulfillable"])
        self.inventory_table.horizontalHeader().setStretchLastSection(True)
        self.inventory_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self.inventory_table, 1)
        row = QHBoxLayout()
        self.inventory_sku = QLineEdit()
        self.inventory_sku.setPlaceholderText("Seller SKU")
        row.addWidget(self.inventory_sku)
        self.inventory_velocity = QLineEdit()
        self.inventory_velocity.setPlaceholderText("Daily units")
        row.addWidget(self.inventory_velocity)
        self.inventory_lead = QLineEdit()
        self.inventory_lead.setPlaceholderText("Lead days")
        row.addWidget(self.inventory_lead)
        self.inventory_safety = QLineEdit()
        self.inventory_safety.setPlaceholderText("Safety days")
        row.addWidget(self.inventory_safety)
        self.calculate_forecast = QPushButton("Calculate")
        self.calculate_forecast.clicked.connect(self._calculate_inventory)
        row.addWidget(self.calculate_forecast)
        layout.addLayout(row)
        self.inventory_status = QLabel("No stock snapshot for this marketplace")
        self.inventory_status.setObjectName("subtle")
        layout.addWidget(self.inventory_status)
        layout.addWidget(QLabel("Purchase orders"))
        self.purchase_table = QTableWidget(0, 6)
        self.purchase_table.setHorizontalHeaderLabels(["Ordered", "SKU", "Units", "Received", "Unit cost", "Status"])
        self.purchase_table.horizontalHeader().setStretchLastSection(True)
        self.purchase_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self.purchase_table, 1)
        purchase_actions = QHBoxLayout()
        create = QPushButton("New purchase order")
        create.clicked.connect(self._create_purchase_order)
        purchase_actions.addWidget(create)
        receive = QPushButton("Receive selected order")
        receive.clicked.connect(self._receive_purchase_order)
        purchase_actions.addWidget(receive)
        purchase_actions.addStretch()
        layout.addLayout(purchase_actions)

    def _build_alerts_page(self):
        _, layout = self._new_page("Listing alerts")
        note = QLabel("Review source evidence before resolving an alert")
        note.setObjectName("subtle")
        layout.addWidget(note)
        self.alerts_table = QTableWidget(0, 6)
        self.alerts_table.setHorizontalHeaderLabels(["Date", "SKU", "Field", "Change", "Source", "Status"])
        self.alerts_table.horizontalHeader().setStretchLastSection(True)
        self.alerts_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self.alerts_table, 1)
        self.alert_note = QLineEdit()
        self.alert_note.setPlaceholderText("Resolution note")
        layout.addWidget(self.alert_note)
        self.resolve_alert_button = QPushButton("Resolve selected alert")
        self.resolve_alert_button.clicked.connect(self._resolve_alert)
        layout.addWidget(self.resolve_alert_button)
        self.alert_status = QLabel("No alerts for this marketplace")
        self.alert_status.setObjectName("subtle")
        layout.addWidget(self.alert_status)

    def _refresh_inventory(self):
        snapshots = self.store.list_stock_snapshots(self.profile.currentData())
        self.inventory_table.setRowCount(len(snapshots))
        for index, row in enumerate(snapshots):
            values = [row[key] for key in ("observed_at", "sku", "fulfillable", "inbound", "reserved", "unfulfillable")]
            for column, value in enumerate(values):
                self.inventory_table.setItem(index, column, QTableWidgetItem(str(value)))
        if not snapshots:
            self.inventory_status.setText("No stock snapshot for this marketplace")
        self._visible_purchase_orders = self.store.list_purchase_orders(self.profile.currentData())
        self.purchase_table.setRowCount(len(self._visible_purchase_orders))
        for index, row in enumerate(self._visible_purchase_orders):
            values = [row["ordered_at"], row["sku"], str(row["quantity"]),
                      str(row["received_quantity"]), self._money(row["unit_cost"]), row["status"]]
            for column, value in enumerate(values):
                self.purchase_table.setItem(index, column, QTableWidgetItem(value))

    def _create_purchase_order(self):
        sku, ok = QInputDialog.getText(self, "Purchase order", "Seller SKU")
        if not ok or not sku.strip():
            return
        quantity, ok = QInputDialog.getInt(self, "Purchase order", "Quantity", 1, 1)
        if not ok:
            return
        cost, ok = QInputDialog.getDouble(self, "Purchase order", "Unit cost in marketplace currency", 0, 0, 1000000, 2)
        if not ok:
            return
        expected, ok = QInputDialog.getText(self, "Purchase order", "Expected date (YYYY-MM-DD)", text=date.today().isoformat())
        if not ok:
            return
        try:
            self.store.create_purchase_order(self.profile.currentData(), sku, quantity,
                int((Decimal(str(cost)) * 100).to_integral_value()), date.today(), date.fromisoformat(expected))
        except ValueError as exc:
            self.inventory_status.setText(f"Purchase order: {exc}")
            return
        self._refresh_inventory()
        self.inventory_status.setText(f"Purchase order created for {sku.strip()}")

    def _receive_purchase_order(self):
        row = self.purchase_table.currentRow()
        if row < 0 or row >= len(self._visible_purchase_orders):
            self.inventory_status.setText("Select a purchase order")
            return
        order = self._visible_purchase_orders[row]
        remaining = order["quantity"] - order["received_quantity"]
        if remaining == 0:
            self.inventory_status.setText("This purchase order is fully received")
            return
        quantity, ok = QInputDialog.getInt(self, "Receive stock", "Units received", remaining, 1, remaining)
        if not ok:
            return
        try:
            self.store.receive_purchase_order(order["id"], date.today(), quantity)
        except ValueError as exc:
            self.inventory_status.setText(f"Receipt: {exc}")
            return
        self._refresh_inventory()
        self.inventory_status.setText(f"Received {quantity} units of {order['sku']} · COGS batch created")

    def _calculate_inventory(self):
        sku = self.inventory_sku.text().strip()
        snapshots = [row for row in self.store.list_stock_snapshots(self.profile.currentData()) if row["sku"] == sku]
        if not snapshots:
            self.inventory_status.setText("No stock snapshot for this SKU")
            return
        latest = max(snapshots, key=lambda row: (row["observed_at"], row["id"]))
        try:
            forecast = forecast_stock(latest["fulfillable"], latest["inbound"],
                Decimal(self.inventory_velocity.text().strip() or "0"),
                int(self.inventory_lead.text().strip() or "0"),
                int(self.inventory_safety.text().strip() or "0"),
                date.fromisoformat(latest["observed_at"]))
        except (InvalidOperation, ValueError, ArithmeticError) as exc:
            self.inventory_status.setText(f"Check forecast inputs: {exc}")
            return
        if forecast.status == "unknown":
            self.inventory_status.setText("Daily sales velocity is required")
        else:
            self.inventory_status.setText(
                f"{forecast.status.capitalize()} · {forecast.days_of_cover:.1f} days of cover · "
                f"Reorder {forecast.reorder_units} · Stock at replenishment {forecast.projected_at_replenishment}")

    def _refresh_alerts(self):
        self._visible_alerts = self.store.list_alerts(self.profile.currentData())
        self.alerts_table.setRowCount(len(self._visible_alerts))
        for index, row in enumerate(self._visible_alerts):
            values = [row["occurred_at"], row["sku"], row["field"],
                      f"{row['old_value']} → {row['new_value']}", row["source"], row["status"]]
            for column, value in enumerate(values):
                self.alerts_table.setItem(index, column, QTableWidgetItem(value))
        self.alert_status.setText(f"{len(self._visible_alerts)} alerts · Select a row to review") if self._visible_alerts else self.alert_status.setText("No alerts for this marketplace")

    def _resolve_alert(self):
        row = self.alerts_table.currentRow()
        if row < 0 and len(self._visible_alerts) == 1:
            row = 0
        if row < 0 or row >= len(self._visible_alerts):
            self.alert_status.setText("Select an alert")
            return
        try:
            self.store.resolve_alert(self._visible_alerts[row]["id"], self.alert_note.text())
        except ValueError as exc:
            self.alert_status.setText(str(exc))
            return
        self.alert_note.clear()
        self._refresh_alerts()

    def analyze_keywords(self):
        phrases = self.keyword_input.toPlainText().splitlines()
        if not any(item.strip() for item in phrases):
            self.coverage_result.setPlainText("Enter at least one target phrase")
            return
        report = analyze_coverage(self.listing_title.text(), self.listing_bullets.toPlainText().splitlines(),
                                  self.listing_description.toPlainText(), self.listing_backend.text(), phrases)
        self.coverage_result.setPlainText("\n".join(
            f"{phrase}: {', '.join(places) if places else 'missing'}" for phrase, places in report.hits.items()))

    def save_draft(self):
        sku = self.listing_sku.text().strip()
        title = self.listing_title.text().strip()
        if not sku or not title:
            self.draft_status.setText("Seller SKU and title are required")
            return
        revision = self.store.save_listing_draft(
            self.profile.currentData(), sku, title,
            [text.strip() for text in self.listing_bullets.toPlainText().splitlines() if text.strip()],
            self.listing_description.toPlainText(), self.listing_backend.text())
        self.draft_status.setText(f"Saved revision {revision} for {sku}")

    def save_credentials(self):
        profile_id = self.profile.currentData()
        saved = []
        try:
            for field, control in self._credential_inputs.items():
                value = control.text().strip()
                if value:
                    self.vault.set(profile_id, field, value)
                    control.clear()
                    saved.append(field.replace("_", " "))
        except Exception as exc:
            self.connection_status.setText(f"Credential store unavailable: {exc.__class__.__name__}")
            return
        self.connection_status.setText("Saved: " + ", ".join(saved) if saved else "No new credentials entered")

    def _start_research(self, provider: str):
        if self._busy:
            return
        query = self.research_query.text().strip()
        if not query:
            self.research_status.setText("Enter a product or supplier query")
            return
        profile_id = self.profile.currentData()
        if not profile_id:
            self.research_status.setText("Select a marketplace profile")
            return
        required = ("tavily_api_key",) if provider == "web" else (
            "lwa_client_id", "lwa_client_secret", "lwa_refresh_token")
        try:
            credentials = {field: self.vault.get(profile_id, field) for field in required}
        except Exception:
            self.research_status.setText("Credential store unavailable")
            return
        if any(not value for value in credentials.values()):
            missing = "Tavily key" if provider == "web" else "Amazon LWA credentials"
            self.research_status.setText(f"{missing} missing. Add it in Settings")
            return
        profile = next(item for item in self.store.list_profiles() if item.id == profile_id)
        job = _ResearchJob(provider, profile, credentials, query)
        self._jobs.append(job)
        self._set_network_busy(True)
        self.research_status.setText("Searching…")
        job.signals.finished.connect(lambda result, j=job: self._research_finished(j, result))
        job.signals.failed.connect(lambda error, j=job: self._research_failed(j, error))
        self.pool.start(job)

    def _research_finished(self, job: _ResearchJob, result):
        self._drop_job(job)
        self._set_network_busy(False)
        if job.provider == "web":
            self.store.save_research_leads(job.profile.id, result)
        self.research_table.setRowCount(len(result))
        for index, item in enumerate(result):
            values = (["Tavily web", item.title, item.url] if job.provider == "web" else
                      ["Amazon catalog", item.title, item.asin])
            for column, value in enumerate(values):
                self.research_table.setItem(index, column, QTableWidgetItem(value))
        source = "Tavily web" if job.provider == "web" else "Amazon catalog"
        self.research_status.setText(
            f"{len(result)} results · Source: {source}" if result else f"No results · Source: {source}")

    def _research_failed(self, job: _ResearchJob, error: str):
        self._drop_job(job)
        self._set_network_busy(False)
        self.research_status.setText(error)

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
        self._refresh_inventory()
        self._refresh_alerts()

    def import_file(self):
        if self._busy:
            return
        if not self.profile.currentData():
            self.status.setText("Select a marketplace profile before importing")
            return
        path, _ = QFileDialog.getOpenFileName(self, "Import seller data", "", "CSV files (*.csv)")
        if not path:
            return
        kind, ok = QInputDialog.getItem(
            self, "Import type", "Data in this file", ["orders", "costs", "expenses", "stock"], 0, False)
        if not ok:
            return
        self._set_network_busy(True)
        self.status.setText("Importing…")
        job = _ImportJob(self.store, self.profile.currentData(), kind, path)
        self._jobs.append(job)
        job.signals.finished.connect(lambda result, j=job: self._import_finished(j, result))
        job.signals.failed.connect(lambda error, j=job: self._import_failed(j, error))
        self.pool.start(job)

    def export_file(self):
        kind, ok = QInputDialog.getItem(self, "Export type", "Marketplace records",
            ["orders", "costs", "expenses", "stock", "purchase_orders", "alerts", "research"], 0, False)
        if not ok:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export seller data", f"aloo-{self.profile.currentData()}-{kind}.csv", "CSV files (*.csv)")
        if not path:
            return
        try:
            count = export_table(self.store, self.profile.currentData(), kind, path)
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "Export failed", str(exc))
            return
        self.status.setText(f"Exported {count} {kind} rows")

    def _import_finished(self, job: _ImportJob, result):
        self._drop_job(job)
        self._set_network_busy(False)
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
        self._drop_job(job)
        self._set_network_busy(False)
        self.status.setText("Import failed")
        QMessageBox.warning(self, "Import failed", error)
