from pathlib import Path
import csv
import os
import psycopg2

PROJECT_ROOT = Path(__file__).resolve().parent.parent
REPORTS_DIR = PROJECT_ROOT / "reports"
REPORTS_DIR.mkdir(exist_ok=True)

SQL_JOBS = [
    ("00_data_quality_audit.csv", PROJECT_ROOT / "sql" / "02_quality_checks" / "01_data_quality_audit.sql", 99),
    ("01_revenue_mom_trends.csv", PROJECT_ROOT / "sql" / "04_analysis" / "01_revenue_mom_trends.sql", 30),
    ("02_delivery_sla_vs_reviews.csv", PROJECT_ROOT / "sql" / "04_analysis" / "02_delivery_sla_vs_reviews.sql", 15),
    ("03_state_logistics_sla.csv", PROJECT_ROOT / "sql" / "04_analysis" / "03_state_logistics_sla.sql", 12),
    ("04_category_pareto.csv", PROJECT_ROOT / "sql" / "04_analysis" / "04_category_pareto.sql", 15),
    ("05_rfm_segment_summary.csv", PROJECT_ROOT / "sql" / "04_analysis" / "05_rfm_segment_summary.sql", 15),
    ("06_cohort_retention_matrix.csv", PROJECT_ROOT / "sql" / "04_analysis" / "06_cohort_retention_matrix.sql", 25),
    ("07_funnel_channel_roi.csv", PROJECT_ROOT / "sql" / "04_analysis" / "07_funnel_channel_roi.sql", 20),
]

HOST = os.getenv("PGHOST", "localhost")
PORT = int(os.getenv("PGPORT", "5432"))
USER = os.getenv("PGUSER", "postgres")
DB_NAME = os.getenv("PGDATABASE", "olist_analytics")


def print_table(headers, rows, max_rows):
    shown = rows[:max_rows]
    if not shown:
        print("(0 rows)")
        return
    str_rows = [["" if v is None else str(v) for v in r] for r in shown]
    widths = [max(len(str(h)), *(len(r[i]) for r in str_rows)) for i, h in enumerate(headers)]
    fmt = " | ".join(f"{{:<{w}}}" for w in widths)
    print(fmt.format(*headers))
    print("-+-".join("-" * w for w in widths))
    for r in str_rows:
        print(fmt.format(*r))
    if len(rows) > max_rows:
        print(f"... ({len(rows) - max_rows} more rows saved in CSV)")


def main():
    password = os.getenv("PGPASSWORD") or input(f"Password for {USER} (visible): ")
    conn = psycopg2.connect(host=HOST, port=PORT, user=USER, password=password, dbname=DB_NAME)
    try:
        with conn.cursor() as cur:
            print("\n=== HEADLINE MART SNAPSHOT ===")
            cur.execute("""
                SELECT
                    COUNT(*) FILTER (WHERE is_delivered) AS delivered_orders,
                    COUNT(DISTINCT customer_unique_id) FILTER (WHERE is_delivered) AS unique_buyers,
                    ROUND(SUM(gmv_price_brl) FILTER (WHERE is_delivered)::numeric, 2) AS delivered_gmv_brl,
                    ROUND(SUM(order_items_total_brl) FILTER (WHERE is_delivered)::numeric, 2) AS total_with_freight_brl,
                    ROUND(AVG(order_items_total_brl) FILTER (WHERE is_delivered)::numeric, 2) AS aov_brl,
                    ROUND(
                        (COUNT(*) FILTER (WHERE is_delivered AND is_late_delivery)::numeric
                         / NULLIF(COUNT(*) FILTER (WHERE is_delivered AND is_late_delivery IS NOT NULL), 0)) * 100.0,
                        2
                    ) AS overall_late_pct,
                    ROUND(AVG(review_score) FILTER (WHERE is_delivered)::numeric, 2) AS avg_review_score
                FROM mart.order_summary;
            """)
            print_table([d[0] for d in cur.description], cur.fetchall(), 5)

            for csv_name, sql_path, preview_n in SQL_JOBS:
                cur.execute(sql_path.read_text(encoding="utf-8-sig"))
                headers = [d[0] for d in cur.description]
                rows = cur.fetchall()
                out_path = REPORTS_DIR / csv_name
                with open(out_path, "w", encoding="utf-8", newline="") as f:
                    writer = csv.writer(f)
                    writer.writerow(headers)
                    writer.writerows(rows)
                print(f"\n=== {csv_name} ({len(rows)} rows) ===")
                print_table(headers, rows, preview_n)

        print(f"\nAll CSV exports saved to: {REPORTS_DIR}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
