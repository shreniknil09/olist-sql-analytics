from pathlib import Path
import csv
import os
import psycopg2

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = PROJECT_ROOT / "data" / "bi"
OUT_DIR.mkdir(parents=True, exist_ok=True)

EXPORTS = [
    (
        "mart_order_summary.csv",
        """
        SELECT
            *,
            CASE delivery_delay_bucket
                WHEN 'Early (>3 days)' THEN 1
                WHEN 'Early (1-3 days)' THEN 2
                WHEN 'On Time (0 days)' THEN 3
                WHEN 'Late (1-3 days)' THEN 4
                WHEN 'Late (4-7 days)' THEN 5
                WHEN 'Late (8-14 days)' THEN 6
                WHEN 'Late (15+ days)' THEN 7
                ELSE 8
            END AS delay_bucket_order
        FROM mart.order_summary
        """,
    ),
    ("mart_seller_performance.csv", "SELECT * FROM mart.seller_performance"),
    ("mart_customer_rfm.csv", "SELECT * FROM mart.customer_rfm"),
    ("mart_cohort_retention.csv", "SELECT * FROM mart.cohort_retention"),
    ("mart_funnel_channel_performance.csv", "SELECT * FROM mart.funnel_channel_performance"),
]

HOST = os.getenv("PGHOST", "localhost")
PORT = int(os.getenv("PGPORT", "5432"))
USER = os.getenv("PGUSER", "postgres")
DB_NAME = os.getenv("PGDATABASE", "olist_analytics")


def main():
    password = os.getenv("PGPASSWORD") or input(f"Password for {USER} (visible): ")
    conn = psycopg2.connect(host=HOST, port=PORT, user=USER, password=password, dbname=DB_NAME)
    try:
        with conn.cursor() as cur:
            for filename, query in EXPORTS:
                cur.execute(query)
                headers = [d[0] for d in cur.description]
                rows = cur.fetchall()
                out_path = OUT_DIR / filename
                with open(out_path, "w", encoding="utf-8", newline="") as f:
                    writer = csv.writer(f)
                    writer.writerow(headers)
                    writer.writerows(rows)
                size_mb = out_path.stat().st_size / (1024 * 1024)
                print(f"Exported {filename:<36} {len(rows):>8,} rows ({size_mb:.2f} MB)")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
