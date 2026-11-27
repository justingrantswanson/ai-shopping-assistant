"""SQLite is authoritative for variant prices, size availability and stock."""
import csv
import hashlib
import sqlite3
from pathlib import Path
from .schema import Filters


def read_csv(path: Path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def dataset_version(root: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted((root / "data").rglob("*")):
        if path.is_file() and path.suffix in {".csv", ".md", ".json"}:
            digest.update(str(path.relative_to(root)).encode())
            digest.update(path.read_bytes())
    return digest.hexdigest()[:16]


def build_catalog(root: Path, database: Path):
    products = read_csv(root / "data/products.csv")
    variants = read_csv(root / "data/variants.csv")
    ids = [p["product_id"] for p in products]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate product IDs")
    variant_ids = [v["variant_id"] for v in variants]
    if len(variant_ids) != len(set(variant_ids)):
        raise ValueError("Duplicate variant IDs")
    for v in variants:
        if v["product_id"] not in ids or int(v["price_cents"]) < 0 or int(v["stock"]) < 0:
            raise ValueError("Invalid product reference, price or stock")
        if v["size"] not in {"XS", "S", "M", "L", "XL"}:
            raise ValueError("Unsupported size")
    database.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(database) as con:
        con.execute("PRAGMA foreign_keys = ON")
        con.executescript("""
            DROP TABLE IF EXISTS variants;
            DROP TABLE IF EXISTS products;
            CREATE TABLE products(product_id TEXT PRIMARY KEY, name TEXT NOT NULL,
                category TEXT NOT NULL, description TEXT NOT NULL, material TEXT,
                color TEXT, tags TEXT, source_kind TEXT);
            CREATE TABLE variants(variant_id TEXT PRIMARY KEY,
                product_id TEXT NOT NULL REFERENCES products(product_id), size TEXT NOT NULL,
                price_cents INTEGER NOT NULL CHECK(price_cents >= 0),
                currency TEXT NOT NULL, stock INTEGER NOT NULL CHECK(stock >= 0));
            CREATE INDEX variant_product ON variants(product_id);
        """)
        con.executemany("INSERT INTO products VALUES(?,?,?,?,?,?,?,?)", [tuple(p[k] for k in (
            "product_id", "name", "category", "description", "material", "color", "tags", "source_kind"
        )) for p in products])
        con.executemany("INSERT INTO variants VALUES(?,?,?,?,?,?)", [(
            v["variant_id"], v["product_id"], v["size"], int(v["price_cents"]), v["currency"], int(v["stock"])
        ) for v in variants])


def catalog_categories(database: Path) -> list[str]:
    """Inventory coverage, independent of size, price and stock filters."""
    with sqlite3.connect(database) as con:
        return [r[0] for r in con.execute("SELECT DISTINCT category FROM products ORDER BY category")]


def eligible_products(database: Path, filters: Filters) -> list[dict]:
    clauses, params = [], []
    if filters.max_price is not None:
        clauses.append("v.price_cents <= ?")
        params.append(round(filters.max_price * 100))
    if filters.size:
        clauses.append("v.size = ?")
        params.append(filters.size)
    if filters.category:
        clauses.append("p.category = ?")
        params.append(filters.category)
    if filters.in_stock:
        clauses.append("v.stock > 0")
    where = " AND ".join(clauses) or "1=1"
    with sqlite3.connect(database) as con:
        con.row_factory = sqlite3.Row
        rows = con.execute(f"""SELECT p.*, v.variant_id, v.size, v.price_cents, v.currency, v.stock
            FROM products p JOIN variants v USING(product_id)
            WHERE {where} ORDER BY p.product_id, v.price_cents, v.size""", params).fetchall()
    grouped = {}
    for row in rows:
        data = dict(row)
        pid = data["product_id"]
        if pid not in grouped:
            grouped[pid] = {k: data[k] for k in (
                "product_id", "name", "category", "description", "material", "color", "tags", "source_kind"
            )}
            grouped[pid]["variants"] = []
        grouped[pid]["variants"].append({k: data[k] for k in (
            "variant_id", "size", "price_cents", "currency", "stock"
        )})
    return list(grouped.values())


def products_satisfy_filters(products: list[dict], filters: Filters) -> bool:
    return all(
        (not filters.category or p["category"] == filters.category)
        and bool(p["variants"])
        and all(
            (not filters.size or v["size"] == filters.size)
            and (filters.max_price is None or v["price_cents"] <= round(filters.max_price * 100))
            and (not filters.in_stock or v["stock"] > 0)
            for v in p["variants"]
        )
        for p in products
    )

