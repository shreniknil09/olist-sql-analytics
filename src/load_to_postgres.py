from pathlib import Path
import os
import psycopg2
from psycopg2 import sql
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCHEMA_SQL = PROJECT_ROOT / "sql" / "00_setup" / "01_create_raw_tables.sql"
RAW_DIR = PROJECT_ROOT / "data" / "raw"

TABLES = [
    ("raw.customers", "olist_customers_dataset.csv"),
    ("raw.geolocation", "olist_geolocation_dataset.csv"),
    ("raw.orders", "olist_orders_dataset.csv"),
    ("raw.order_items", "olist_order_items_dataset.csv"),
    ("raw.order_payments", "olist_order_payments_dataset.csv"),
    ("raw.order_reviews", "olist_order_reviews_dataset.csv"),
    ("raw.products", "olist_products_dataset.csv"),
    ("raw.sellers", "olist_sellers_dataset.csv"),
    ("raw.category_translation", "product_category_name_translation.csv"),
    ("raw.mql", "olist_marketing_qualified_leads_dataset.csv"),
    ("raw.closed_deals", "olist_closed_deals_dataset.csv"),
]

HOST = os.getenv("PGHOST", "localhost")
PORT = int(os.getenv("PGPORT", "5432"))
USER = os.getenv("PGUSER", "postgres")
DB_NAME = "olist_analytics"


def main():
    if not SCHEMA_SQL.exists():
        raise FileNotFoundError(
            f"Missing {SCHEMA_SQL}. Create sql/00_setup/01_create_raw_tables.sql first."
        )

    missing = [csv for _, csv in TABLES if not (RAW_DIR / csv).exists()]
    if missing:
        raise FileNotFoundError(f"Missing CSV(s) in {RAW_DIR}: {missing}")

    password = os.getenv("PGPASSWORD") or input(f"Password for {USER} (visible): ")

    # 1. Create database in autocommit mode (outside any transaction block)
    admin_conn = psycopg2.connect(
        host=HOST, port=PORT, user=USER, password=password, dbname="postgres"
    )
    try:
        admin_conn.rollback()
        admin_conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        with admin_conn.cursor() as cur:
            try:
                cur.execute(
                    sql.SQL("CREATE DATABASE {}").format(sql.Identifier(DB_NAME))
                )
                print(f"Created database: {DB_NAME}")
            except psycopg2.errors.DuplicateDatabase:
                print(f"Database already exists: {DB_NAME}")
    finally:
        admin_conn.close()

    # 2. Create schemas/tables and bulk-load all 11 CSVs (idempotent)
    conn = psycopg2.connect(
        host=HOST, port=PORT, user=USER, password=password, dbname=DB_NAME
    )
    try:
        conn.autocommit = False
        with conn.cursor() as cur:
            cur.execute(SCHEMA_SQL.read_text(encoding="utf-8-sig"))
            table_list = ", ".join(t for t, _ in TABLES)
            cur.execute(f"TRUNCATE TABLE {table_list};")

            for table, csv_name in TABLES:
                csv_path = RAW_DIR / csv_name
                print(f"Loading {table} <- {csv_name} ...")
                with open(csv_path, "r", encoding="utf-8-sig", newline="") as f:
                    cur.copy_expert(
                        f"COPY {table} FROM STDIN WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')",
                        f,
                    )
        conn.commit()

        conn.autocommit = True
        with conn.cursor() as cur:
            cur.execute("ANALYZE;")
            print("\n=== VERIFIED ROW COUNTS ===")
            for table, _ in TABLES:
                cur.execute(f"SELECT COUNT(*) FROM {table};")
                print(f"{table:<28} {cur.fetchone()[0]:>10,}")
    except Exception:
        if not conn.autocommit:
            conn.rollback()
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    main()
