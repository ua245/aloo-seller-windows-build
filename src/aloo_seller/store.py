import json
import sqlite3
from datetime import date
from pathlib import Path

from .models import MarketplaceProfile, Product, Provenance


class Store:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS schema_version (version INTEGER NOT NULL);
                CREATE TABLE IF NOT EXISTS profiles (
                    id TEXT PRIMARY KEY, marketplace_id TEXT NOT NULL,
                    currency TEXT NOT NULL, name TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS products (
                    profile_id TEXT NOT NULL REFERENCES profiles(id), sku TEXT NOT NULL,
                    asin TEXT, title TEXT NOT NULL, source TEXT NOT NULL,
                    observed_at TEXT NOT NULL, reference TEXT NOT NULL,
                    PRIMARY KEY (profile_id, sku)
                );
                CREATE TABLE IF NOT EXISTS imports (
                    id TEXT PRIMARY KEY, digest TEXT NOT NULL, kind TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS orders (
                    profile_id TEXT NOT NULL REFERENCES profiles(id), order_id TEXT NOT NULL,
                    sku TEXT NOT NULL, ordered_at TEXT NOT NULL, quantity INTEGER NOT NULL,
                    item_revenue INTEGER NOT NULL, shipping_revenue INTEGER NOT NULL,
                    amazon_fees INTEGER NOT NULL, refunds INTEGER NOT NULL,
                    source TEXT NOT NULL, observed_at TEXT NOT NULL, reference TEXT NOT NULL,
                    PRIMARY KEY (profile_id, order_id, sku)
                );
                CREATE TABLE IF NOT EXISTS cost_batches (
                    id INTEGER PRIMARY KEY, profile_id TEXT NOT NULL REFERENCES profiles(id),
                    sku TEXT NOT NULL, received_at TEXT NOT NULL, quantity INTEGER NOT NULL,
                    unit_cost INTEGER NOT NULL, source TEXT NOT NULL,
                    observed_at TEXT NOT NULL, reference TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS expenses (
                    profile_id TEXT NOT NULL REFERENCES profiles(id), expense_id TEXT NOT NULL,
                    incurred_at TEXT NOT NULL, amount INTEGER NOT NULL, category TEXT NOT NULL,
                    sku TEXT, source TEXT NOT NULL, observed_at TEXT NOT NULL, reference TEXT NOT NULL,
                    PRIMARY KEY (profile_id, expense_id)
                );
                CREATE TABLE IF NOT EXISTS listing_drafts (
                    profile_id TEXT NOT NULL REFERENCES profiles(id), sku TEXT NOT NULL,
                    revision INTEGER NOT NULL, title TEXT NOT NULL, bullets TEXT NOT NULL,
                    description TEXT NOT NULL, backend_terms TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (profile_id, sku, revision)
                );
                CREATE TABLE IF NOT EXISTS keyword_lists (
                    profile_id TEXT NOT NULL REFERENCES profiles(id), name TEXT NOT NULL,
                    keywords TEXT NOT NULL, updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (profile_id, name)
                );
                CREATE TABLE IF NOT EXISTS research_leads (
                    profile_id TEXT NOT NULL REFERENCES profiles(id), query TEXT NOT NULL,
                    url TEXT NOT NULL, title TEXT NOT NULL, snippet TEXT NOT NULL,
                    source TEXT NOT NULL, observed_at TEXT NOT NULL,
                    PRIMARY KEY (profile_id, query, url)
                );
                CREATE TABLE IF NOT EXISTS stock_snapshots (
                    id INTEGER PRIMARY KEY, profile_id TEXT NOT NULL REFERENCES profiles(id),
                    sku TEXT NOT NULL, observed_at TEXT NOT NULL,
                    fulfillable INTEGER NOT NULL, inbound INTEGER NOT NULL,
                    reserved INTEGER NOT NULL, unfulfillable INTEGER NOT NULL,
                    source TEXT NOT NULL, imported_at TEXT NOT NULL, reference TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS purchase_orders (
                    id INTEGER PRIMARY KEY, profile_id TEXT NOT NULL REFERENCES profiles(id),
                    sku TEXT NOT NULL, quantity INTEGER NOT NULL, received_quantity INTEGER NOT NULL DEFAULT 0,
                    unit_cost INTEGER NOT NULL, ordered_at TEXT NOT NULL, expected_at TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'open'
                );
                CREATE TABLE IF NOT EXISTS purchase_receipts (
                    id INTEGER PRIMARY KEY, purchase_order_id INTEGER NOT NULL REFERENCES purchase_orders(id),
                    cost_batch_id INTEGER NOT NULL REFERENCES cost_batches(id),
                    quantity INTEGER NOT NULL, received_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS alerts (
                    id INTEGER PRIMARY KEY, profile_id TEXT NOT NULL REFERENCES profiles(id),
                    sku TEXT NOT NULL, field TEXT NOT NULL, old_value TEXT NOT NULL,
                    new_value TEXT NOT NULL, occurred_at TEXT NOT NULL,
                    source TEXT NOT NULL, reference TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'open', resolution_note TEXT,
                    UNIQUE(profile_id,sku,field,old_value,new_value,occurred_at,source,reference)
                );
            """)
            if db.execute("SELECT COUNT(*) FROM schema_version").fetchone()[0] == 0:
                db.execute("INSERT INTO schema_version VALUES (7)")
            else:
                db.execute("UPDATE schema_version SET version = 7 WHERE version < 7")

    def _connect(self):
        # Workers and the UI both open short-lived connections; allow cross-thread
        # use and wait briefly instead of raising "database is locked".
        db = sqlite3.connect(self.path, timeout=30, check_same_thread=False)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        db.execute("PRAGMA journal_mode = WAL")
        db.execute("PRAGMA busy_timeout = 30000")
        return db

    def add_profile(self, profile: MarketplaceProfile):
        with self._connect() as db:
            db.execute("INSERT INTO profiles VALUES (?, ?, ?, ?) ON CONFLICT(id) DO UPDATE SET name=excluded.name",
                       (profile.id, profile.marketplace_id, profile.currency, profile.name))

    def list_profiles(self) -> list[MarketplaceProfile]:
        with self._connect() as db:
            return [MarketplaceProfile(**dict(row)) for row in db.execute("SELECT * FROM profiles ORDER BY id")]

    def add_product(self, product: Product):
        with self._connect() as db:
            db.execute("""INSERT INTO products VALUES (?, ?, ?, ?, ?, ?, ?)
                       ON CONFLICT(profile_id, sku) DO UPDATE SET asin=excluded.asin,
                       title=excluded.title, source=excluded.source,
                       observed_at=excluded.observed_at, reference=excluded.reference""",
                       (product.profile_id, product.sku, product.asin, product.title,
                        product.provenance.source, product.provenance.observed_at.isoformat(),
                        product.provenance.reference))

    def list_products(self, profile_id: str) -> list[Product]:
        with self._connect() as db:
            return [Product(profile_id=row["profile_id"], sku=row["sku"], asin=row["asin"],
                            title=row["title"], provenance=Provenance(source=row["source"],
                            observed_at=row["observed_at"], reference=row["reference"]))
                    for row in db.execute("SELECT * FROM products WHERE profile_id=? ORDER BY sku", (profile_id,))]

    def record_import(self, import_id: str, digest: str, kind: str) -> bool:
        with self._connect() as db:
            cursor = db.execute("INSERT OR IGNORE INTO imports VALUES (?, ?, ?)", (import_id, digest, kind))
            return cursor.rowcount == 1

    def import_rows(self, profile_id: str, kind: str, digest: str, rows: list[dict], reference: str, observed_at: str) -> bool:
        import_id = f"{profile_id}:{kind}:{digest}"
        columns = {
            "orders": ("order_id", "sku", "ordered_at", "quantity", "item_revenue", "shipping_revenue", "amazon_fees", "refunds"),
            "costs": ("sku", "received_at", "quantity", "unit_cost"),
            "expenses": ("expense_id", "incurred_at", "amount", "category", "sku"),
            "stock": ("sku", "observed_at", "fulfillable", "inbound", "reserved", "unfulfillable"),
        }[kind]
        table = {"orders": "orders", "costs": "cost_batches", "expenses": "expenses",
                 "stock": "stock_snapshots"}[kind]
        with self._connect() as db:
            exists = db.execute("SELECT 1 FROM imports WHERE id = ?", (import_id,)).fetchone()
            if exists:
                return False
            names = ("profile_id",) + columns + ("source", "imported_at" if kind == "stock" else "observed_at", "reference")
            placeholders = ",".join("?" for _ in names)
            for row in rows:
                values = (profile_id,) + tuple(row[name] for name in columns) + ("csv", observed_at, reference)
                db.execute(f"INSERT INTO {table} ({','.join(names)}) VALUES ({placeholders})", values)
            db.execute("INSERT INTO imports VALUES (?, ?, ?)", (import_id, digest, kind))
        return True

    def _list(self, table: str, profile_id: str) -> list[dict]:
        with self._connect() as db:
            return [dict(row) for row in db.execute(f"SELECT * FROM {table} WHERE profile_id = ? ORDER BY rowid", (profile_id,))]

    def list_orders(self, profile_id: str) -> list[dict]:
        return self._list("orders", profile_id)

    def list_cost_batches(self, profile_id: str) -> list[dict]:
        return self._list("cost_batches", profile_id)

    def list_expenses(self, profile_id: str) -> list[dict]:
        return self._list("expenses", profile_id)

    def list_stock_snapshots(self, profile_id: str) -> list[dict]:
        return self._list("stock_snapshots", profile_id)

    def create_purchase_order(self, profile_id: str, sku: str, quantity: int, unit_cost: int,
                              ordered_at: date, expected_at: date) -> int:
        if not sku.strip() or quantity <= 0 or unit_cost < 0:
            raise ValueError("SKU and positive quantity with nonnegative unit cost are required")
        if expected_at < ordered_at:
            raise ValueError("expected date cannot precede ordered date")
        with self._connect() as db:
            cursor = db.execute("""INSERT INTO purchase_orders
                (profile_id,sku,quantity,unit_cost,ordered_at,expected_at)
                VALUES (?,?,?,?,?,?)""",
                (profile_id, sku.strip(), quantity, unit_cost, ordered_at.isoformat(), expected_at.isoformat()))
            return cursor.lastrowid

    def receive_purchase_order(self, order_id: int, received_at: date, quantity: int) -> int:
        if quantity <= 0:
            raise ValueError("receipt quantity must be positive")
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            order = db.execute("SELECT * FROM purchase_orders WHERE id=?", (order_id,)).fetchone()
            if order is None:
                raise ValueError("unknown purchase order")
            if quantity > order["quantity"] - order["received_quantity"]:
                raise ValueError("receipt exceeds remaining quantity")
            if received_at.isoformat() < order["ordered_at"]:
                raise ValueError("receipt date cannot precede order")
            cursor = db.execute("""INSERT INTO cost_batches
                (profile_id,sku,received_at,quantity,unit_cost,source,observed_at,reference)
                VALUES (?,?,?,?,?,'purchase_order',CURRENT_TIMESTAMP,?)""",
                (order["profile_id"], order["sku"], received_at.isoformat(), quantity,
                 order["unit_cost"], str(order_id)))
            batch_id = cursor.lastrowid
            db.execute("""INSERT INTO purchase_receipts
                (purchase_order_id,cost_batch_id,quantity,received_at) VALUES (?,?,?,?)""",
                (order_id, batch_id, quantity, received_at.isoformat()))
            received = order["received_quantity"] + quantity
            db.execute("UPDATE purchase_orders SET received_quantity=?, status=? WHERE id=?",
                       (received, "received" if received == order["quantity"] else "partial", order_id))
            return batch_id

    def list_purchase_orders(self, profile_id: str) -> list[dict]:
        return self._list("purchase_orders", profile_id)

    def record_alert(self, profile_id: str, sku: str, field: str, old_value: str,
                     new_value: str, occurred_at: str, source: str, reference: str) -> int:
        with self._connect() as db:
            db.execute("""INSERT OR IGNORE INTO alerts
                (profile_id,sku,field,old_value,new_value,occurred_at,source,reference)
                VALUES (?,?,?,?,?,?,?,?)""",
                (profile_id, sku, field, old_value, new_value, occurred_at, source, reference))
            return db.execute("""SELECT id FROM alerts WHERE profile_id=? AND sku=? AND field=?
                AND old_value=? AND new_value=? AND occurred_at=? AND source=? AND reference=?""",
                (profile_id, sku, field, old_value, new_value, occurred_at, source, reference)).fetchone()[0]

    def resolve_alert(self, alert_id: int, note: str) -> None:
        if not note.strip():
            raise ValueError("resolution note is required")
        with self._connect() as db:
            cursor = db.execute("UPDATE alerts SET status='resolved', resolution_note=? WHERE id=?",
                                (note.strip(), alert_id))
            if cursor.rowcount == 0:
                raise ValueError("unknown alert")

    def list_alerts(self, profile_id: str) -> list[dict]:
        return self._list("alerts", profile_id)

    def save_listing_draft(self, profile_id: str, sku: str, title: str, bullets: list[str],
                           description: str, backend_terms: str) -> int:
        with self._connect() as db:
            revision = db.execute("SELECT COALESCE(MAX(revision), 0) + 1 FROM listing_drafts WHERE profile_id=? AND sku=?",
                                  (profile_id, sku)).fetchone()[0]
            db.execute("INSERT INTO listing_drafts (profile_id,sku,revision,title,bullets,description,backend_terms) VALUES (?,?,?,?,?,?,?)",
                       (profile_id, sku, revision, title, json.dumps(bullets), description, backend_terms))
        return revision

    def get_listing_draft(self, profile_id: str, sku: str, revision: int | None = None) -> dict | None:
        with self._connect() as db:
            if revision is None:
                row = db.execute("SELECT * FROM listing_drafts WHERE profile_id=? AND sku=? ORDER BY revision DESC LIMIT 1",
                                 (profile_id, sku)).fetchone()
            else:
                row = db.execute("SELECT * FROM listing_drafts WHERE profile_id=? AND sku=? AND revision=?",
                                 (profile_id, sku, revision)).fetchone()
        if row is None:
            return None
        result = dict(row)
        result["bullets"] = json.loads(result["bullets"])
        return result

    def save_keyword_list(self, profile_id: str, name: str, keywords: list[str]) -> None:
        unique = list(dict.fromkeys(keyword.strip() for keyword in keywords if keyword.strip()))
        with self._connect() as db:
            db.execute("INSERT INTO keyword_lists (profile_id,name,keywords) VALUES (?,?,?) "
                       "ON CONFLICT(profile_id,name) DO UPDATE SET keywords=excluded.keywords, updated_at=CURRENT_TIMESTAMP",
                       (profile_id, name, json.dumps(unique)))

    def get_keyword_list(self, profile_id: str, name: str) -> list[str] | None:
        with self._connect() as db:
            row = db.execute("SELECT keywords FROM keyword_lists WHERE profile_id=? AND name=?", (profile_id, name)).fetchone()
        return json.loads(row[0]) if row else None

    def save_research_leads(self, profile_id: str, leads: list) -> None:
        with self._connect() as db:
            for lead in leads:
                db.execute("""INSERT INTO research_leads VALUES (?,?,?,?,?,?,?)
                           ON CONFLICT(profile_id,query,url) DO UPDATE SET title=excluded.title,
                           snippet=excluded.snippet, observed_at=excluded.observed_at""",
                           (profile_id, lead.query, lead.url, lead.title, lead.snippet,
                            lead.source, lead.observed_at.isoformat()))

    def list_research_leads(self, profile_id: str) -> list[dict]:
        return self._list("research_leads", profile_id)
