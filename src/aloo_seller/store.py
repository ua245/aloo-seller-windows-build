import sqlite3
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
            """)
            if db.execute("SELECT COUNT(*) FROM schema_version").fetchone()[0] == 0:
                db.execute("INSERT INTO schema_version VALUES (1)")

    def _connect(self):
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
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
