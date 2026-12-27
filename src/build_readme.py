from pathlib import Path
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
REPORTS_DIR = PROJECT_ROOT / "reports"
README_PATH = PROJECT_ROOT / "README.md"
FENCE = chr(96) * 3


def load_csv(name: str) -> pd.DataFrame:
    path = REPORTS_DIR / name
    if not path.exists():
        raise FileNotFoundError(f"Missing {path}. Run `python src/export_analysis.py` first.")
    return pd.read_csv(path)


def to_num(df: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    out = df.copy()
    for c in cols:
        if c in out.columns:
            out[c] = pd.to_numeric(out[c], errors="coerce")
    return out


def md_table(headers: list[str], rows: list[list[str]]) -> str:
    sep = ["---"] * len(headers)
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join(sep) + " |"]
    for r in rows:
        lines.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(lines)


def fmt_int(val) -> str:
    return f"{int(round(float(val))):,}" if pd.notna(val) else "N/A"


def fmt_brl(val, decimals: int = 0) -> str:
    return f"R$ {float(val):,.{decimals}f}" if pd.notna(val) else "N/A"


def fmt_pct(val, decimals: int = 2) -> str:
    return f"{float(val):.{decimals}f}%" if pd.notna(val) else "N/A"


def main():
    audit = load_csv("00_data_quality_audit.csv")
    rev = to_num(
        load_csv("01_revenue_mom_trends.csv"),
        ["delivered_orders", "gmv_brl", "total_with_freight_brl", "aov_brl", "late_rate_pct", "avg_review_score"],
    )
    sla = to_num(
        load_csv("02_delivery_sla_vs_reviews.csv"),
        ["delivered_orders", "order_share_pct", "reviewed_orders", "avg_actual_days", "avg_review_score", "pct_1_star", "pct_5_star"],
    )
    state = to_num(
        load_csv("03_state_logistics_sla.csv"),
        ["gmv_rank", "delivered_orders", "gmv_brl", "gmv_share_pct", "avg_freight_brl", "freight_share_pct", "median_delivery_days", "p90_delivery_days", "late_rate_pct", "avg_review_score"],
    )
    cat = to_num(
        load_csv("04_category_pareto.csv"),
        ["gmv_rank", "orders", "items_sold", "gmv_brl", "gmv_share_pct", "cum_gmv_share_pct", "freight_share_pct", "late_rate_pct", "avg_review_score"],
    )
    rfm = to_num(
        load_csv("05_rfm_segment_summary.csv"),
        ["buyers", "buyer_share_pct", "total_revenue_brl", "revenue_share_pct", "avg_recency_days", "avg_frequency", "avg_monetary_brl", "buyers_with_late_order_pct", "avg_review_score"],
    )
    cohort = to_num(
        load_csv("06_cohort_retention_matrix.csv"),
        ["cohort_size", "m1_pct", "m2_pct", "m3_pct", "m4_pct", "m5_pct", "m6_pct"],
    )
    funnel = to_num(
        load_csv("07_funnel_channel_roi.csv"),
        [
            "total_mqls", "closed_deals", "mql_to_deal_pct", "activated_sellers", "deal_to_active_pct",
            "avg_days_to_close", "avg_days_to_first_order", "delivered_orders", "delivered_gmv_brl",
            "gmv_share_pct", "avg_gmv_per_closed_deal", "avg_gmv_per_active_seller",
            "late_delivery_rate_pct", "avg_review_score_weighted",
        ],
    )

    audit_map = dict(zip(audit["check_name"], audit["metric_value"]))
    audit_fails = int((audit["status"] == "FAIL").sum())
    audit_warns = int((audit["status"] == "WARN").sum())

    def get_a(key: str) -> str:
        val = audit_map.get(key)
        return str(val) if val is not None else "N/A"

    def get_a_int(key: str) -> str:
        val = audit_map.get(key)
        try:
            return f"{int(val):,}"
        except (TypeError, ValueError):
            return str(val) if val is not None else "N/A"

    # Headline revenue & volume metrics
    delivered_orders = int(rev["delivered_orders"].sum())
    total_gmv = rev["gmv_brl"].sum()
    total_with_freight = rev["total_with_freight_brl"].sum()
    aov_weighted = total_with_freight / delivered_orders if delivered_orders else 0.0
    unique_buyers = int(rfm["buyers"].sum())

    def is_full(cov):
        if isinstance(cov, str) and "/" in cov:
            a, b = cov.split("/")
            return a.strip() == b.strip()
        return False

    rev_full = rev[rev["month_coverage"].apply(is_full)]
    peak_month_row = (rev_full if not rev_full.empty else rev).sort_values("gmv_brl", ascending=False).iloc[0]

    # Delivery SLA metrics
    sla_orders_total = int(sla["delivered_orders"].sum())
    late_df = sla[sla["delivery_delay_bucket"].str.startswith("Late")]
    ontime_df = sla[sla["delivery_delay_bucket"].str.startswith(("Early", "On Time"))]
    late_orders = int(late_df["delivered_orders"].sum())
    overall_late_pct = (late_orders / sla_orders_total * 100.0) if sla_orders_total else 0.0

    def weighted_avg_review(frame: pd.DataFrame) -> float:
        denom = frame["reviewed_orders"].sum()
        return float((frame["avg_review_score"] * frame["reviewed_orders"]).sum() / denom) if denom else float("nan")

    avg_review_overall = weighted_avg_review(sla)
    avg_review_ontime = weighted_avg_review(ontime_df)
    avg_review_late = weighted_avg_review(late_df)
    sla_lookup = sla.set_index("delivery_delay_bucket")
    late_15_row = sla_lookup.loc["Late (15+ days)"] if "Late (15+ days)" in sla_lookup.index else None
    early_3_row = sla_lookup.loc["Early (>3 days)"] if "Early (>3 days)" in sla_lookup.index else None

    # State metrics
    top3_state_share = state.head(3)["gmv_share_pct"].sum()
    top_state = state.iloc[0]
    big_states = state[state["delivered_orders"] >= 500]
    worst_state = (big_states if not big_states.empty else state).sort_values("late_rate_pct", ascending=False).iloc[0]

    # Category Pareto metrics
    tier_a_cats = int((cat["abc_tier"] == "A (Core 80%)").sum())
    total_cats = len(cat)
    top3_cats = ", ".join(f"`{r.category_en}` ({r.gmv_share_pct:.1f}%)" for r in cat.head(3).itertuples())
    big_cats = cat[cat["orders"] >= 500]
    worst_cat = (big_cats if not big_cats.empty else cat).sort_values("late_rate_pct", ascending=False).iloc[0]

    # RFM & Repeat buyers
    repeat_mask = rfm["rfm_segment"].isin(["VIP Repeat Buyers", "Loyal Repeaters"])
    repeat_buyers = int(rfm.loc[repeat_mask, "buyers"].sum())
    repeat_buyer_pct = repeat_buyers / unique_buyers * 100.0 if unique_buyers else 0.0
    repeat_rev_pct = rfm.loc[repeat_mask, "revenue_share_pct"].sum()
    top_rfm_row = rfm.sort_values("total_revenue_brl", ascending=False).iloc[0]

    # Cohort retention
    large_cohorts = cohort[(cohort["cohort_size"] >= 100) & cohort["m1_pct"].notna()]
    m1_median = large_cohorts["m1_pct"].median() if not large_cohorts.empty else float("nan")
    m1_max = large_cohorts["m1_pct"].max() if not large_cohorts.empty else float("nan")

    # Marketing funnel ROI
    total_mqls = int(funnel["total_mqls"].sum())
    total_closed = int(funnel["closed_deals"].sum())
    total_active_sellers = int(funnel["activated_sellers"].sum())
    total_funnel_gmv = funnel["delivered_gmv_brl"].sum()
    reliable_f = funnel[funnel["sample_flag"] == "Reliable (>=100 MQLs)"].copy()
    named_reliable = reliable_f[reliable_f["origin"].fillna("unknown").astype(str).str.lower() != "unknown"]
    pool = named_reliable if not named_reliable.empty else reliable_f
    top_mql_channel = pool.sort_values("total_mqls", ascending=False).iloc[0]
    top_gmv_channel = pool.sort_values("delivered_gmv_brl", ascending=False).iloc[0]
    top_yield_channel = pool.sort_values("avg_gmv_per_closed_deal", ascending=False).iloc[0]
    sla_pool = pool[pool["delivered_orders"] >= 20] if (pool["delivered_orders"] >= 20).any() else pool
    worst_sla_channel = sla_pool.sort_values("late_delivery_rate_pct", ascending=False).iloc[0]

    # Markdown tables
    kpi_tbl = md_table(
        ["Metric", "Verified Value"],
        [
            ["Delivered Orders", fmt_int(delivered_orders)],
            ["Unique Delivered Buyers (`customer_unique_id`)", fmt_int(unique_buyers)],
            ["Delivered Product GMV (excl. freight)", fmt_brl(total_gmv)],
            ["Total Delivered Value (incl. freight)", fmt_brl(total_with_freight)],
            ["Weighted AOV (incl. freight)", fmt_brl(aov_weighted, 2)],
            ["Overall Late Delivery Rate (`delay_days > 0`)", fmt_pct(overall_late_pct)],
            ["Weighted Avg Review Score (SLA-tracked)", f"{avg_review_overall:.2f} / 5"],
            ["Repeat Buyer Share (2+ delivered orders)", f"{repeat_buyer_pct:.2f}% ({repeat_buyers:,} buyers)"],
            ["Marketing Funnel (`mql` -> `closed_deals` -> active)", f"{total_mqls:,} -> {total_closed:,} -> {total_active_sellers:,}"],
            ["Funnel-Acquired Seller Delivered GMV", fmt_brl(total_funnel_gmv)],
        ],
    )

    sla_tbl = md_table(
        ["Delay Bucket", "Orders", "Share %", "Avg Days", "Avg Review", "1-Star %", "5-Star %"],
        [
            [
                r.delivery_delay_bucket,
                fmt_int(r.delivered_orders),
                fmt_pct(r.order_share_pct, 1),
                f"{r.avg_actual_days:.1f}" if pd.notna(r.avg_actual_days) else "N/A",
                f"{r.avg_review_score:.2f}" if pd.notna(r.avg_review_score) else "N/A",
                fmt_pct(r.pct_1_star, 1),
                fmt_pct(r.pct_5_star, 1),
            ]
            for r in sla.itertuples()
        ],
    )

    funnel_tbl = md_table(
        ["Channel (`origin`)", "MQLs", "Deals", "MQL->Deal %", "Active Sellers", "Delivered GMV", "GMV / Deal", "Late %", "Review"],
        [
            [
                r.origin,
                fmt_int(r.total_mqls),
                fmt_int(r.closed_deals),
                fmt_pct(r.mql_to_deal_pct, 1),
                fmt_int(r.activated_sellers),
                fmt_brl(r.delivered_gmv_brl),
                fmt_brl(r.avg_gmv_per_closed_deal),
                fmt_pct(r.late_delivery_rate_pct, 1),
                f"{r.avg_review_score_weighted:.2f}" if pd.notna(r.avg_review_score_weighted) else "N/A",
            ]
            for r in reliable_f.sort_values("delivered_gmv_brl", ascending=False).itertuples()
        ],
    )

    audit_summary_tbl = md_table(
        ["Data-Quality / Trap Audit Check", "Result"],
        [
            ["Audit `FAIL` checks / `WARN` checks", f"{audit_fails} FAIL | {audit_warns} WARN"],
            ["Orders purchase date range", get_a("orders purchase date range")],
            ["MQL first contact date range", get_a("mql first_contact_date range")],
            ["Closed deals won date range", get_a("closed_deals won_date range")],
            ["Naive `order_items x order_payments` fan-out rows avoided", get_a_int("naive items x payments extra fan-out rows")],
            ["Orders with `>1` item row / `>1` distinct seller", f"{get_a_int('orders with >1 item row')} / {get_a_int('orders with >1 distinct seller')}"],
            ["Extra review rows (`>1` review per order)", get_a_int("order_reviews: extra rows (>1 review per order)")],
            ["`closed_deals` matching `raw.mql` / `raw.sellers`", f"{get_a_int('closed_deals matching mql (mql_id)')} / {get_a_int('closed_deals sellers present in raw.sellers')}"],
            ["`closed_deals` sellers with >=1 delivered order", get_a_int("closed_deals sellers with >=1 delivered order")],
            ["Products missing English translation / blank category", f"{get_a_int('products missing English category translation')} / {get_a_int('products with NULL/blank category')}"],
        ],
    )

    late_15_line = (
        f"**`Late (15+ days)`** orders drop to **{late_15_row['avg_review_score']:.2f}/5** with **{late_15_row['pct_1_star']:.1f}% 1-star reviews**"
        if late_15_row is not None
        else "Severely late orders suffer sharp review drops"
    )
    early_3_line = (
        f"vs. **{early_3_row['avg_review_score']:.2f}/5** and **{early_3_row['pct_1_star']:.1f}% 1-star** when **`Early (>3 days)`**"
        if early_3_row is not None
        else ""
    )

    readme = f"""# Olist E-Commerce & Seller Acquisition Funnel — PostgreSQL Analytics

![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Layered%20SQL-336791?style=for-the-badge&logo=postgresql&logoColor=white)
![Python](https://img.shields.io/badge/Python-Pipeline%20%26%20Charts-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Testing](https://img.shields.io/badge/unittest-Output%20Checks-0F766E?style=for-the-badge)

An end-to-end **production-style PostgreSQL analytics project** connecting **two Olist datasets** (Core Brazilian E-Commerce + Marketing Funnel) through a **`raw` -> `staging` -> `mart`** architecture to answer one executive question:

> **Which seller acquisition channels bring in sellers who drive real GMV and hit delivery SLAs, where are late deliveries eroding ratings, and how should retention efforts target buyers?**

---

## Key Verified KPI Snapshot

{kpi_tbl}

---

## Layered Architecture (`raw` -> `staging` -> `mart`)

Instead of piling ad-hoc queries onto raw CSVs, this project models the database like a real analytics engineering team—preventing `order_items x order_payments` fan-out bugs, fixing raw column spelling typos (`product_name_lenght`), comparing `DATE`s instead of midnight timestamps for SLA delays, deduping multiple reviews per order via `ROW_NUMBER()`, and linking `customer_unique_id` for true repeat-buyer metrics.

{FENCE}mermaid
flowchart LR
    A["11 Raw CSVs<br/>(9 E-Commerce + 2 Funnel)"] --> B["raw schema<br/>(Unmodified landing tables)"]
    B --> C["staging schema<br/>(Cleaned views, typo fixes,<br/>dedup flags, median geo)"]
    C --> D["02_quality_checks<br/>(Key, fan-out & bridge audit)"]
    C --> E["mart schema<br/>(5 indexed analytical tables)"]
    E --> F["04_analysis<br/>(7 modular SQL queries)"]
    F --> G["reports/ CSVs & Charts"]
{FENCE}

* **`mart.order_summary`** — exact 1-row-per-order grain (pre-aggregated items/payments, `DISTINCT ON` primary payment, latest review only).
* **`mart.seller_performance`** — bridges `staging.sellers` with `staging.closed_deals` and `staging.mql` at `seller_order` grain, tracking `days_to_first_order`.
* **`mart.customer_rfm`** — buyer-level RFM on `customer_unique_id` using explicit frequency buckets (avoids arbitrary `NTILE(5)` ties across 1-order buyers).
* **`mart.cohort_retention`** — monthly acquisition cohorts and delivered retention rates.
* **`mart.funnel_channel_performance`** — additive channel rollup from MQLs through activated sellers, delivered GMV, weighted late rates, and weighted review scores.

---

## Visual Highlights & Findings

### 1. Monthly Revenue Growth & Peak Demand
![Monthly Delivered GMV and 3-Month Rolling Trend](reports/charts/01_revenue_mom_trend.png)

* **Peak full month:** **`{peak_month_row['purchase_month']}`** generated **`{fmt_brl(peak_month_row['gmv_brl'])}`** across **`{fmt_int(peak_month_row['delivered_orders'])}`** delivered orders (`month_coverage`: `{peak_month_row['month_coverage']}`). Partial boundary months are shaded gray so they are never misread as growth drops.

### 2. Delivery SLA Breach Cost (Ratings & 1-Star Surge)
![Delivery SLA vs Review Score and 1-Star Rate](reports/charts/02_delivery_sla_reviews.png)

* **On-time/early vs. late gap:** On-time/early orders average **`{avg_review_ontime:.2f}/5`** vs. **`{avg_review_late:.2f}/5`** when late (`{overall_late_pct:.2f}%` of `{sla_orders_total:,}` SLA-tracked delivered orders arrive late).
* **Severe delay penalty:** {late_15_line} {early_3_line}.

{sla_tbl}

### 3. Geography, Category Pareto (80/20) & Buyer Retention
![RFM Buyer Segments Share Comparison](reports/charts/03_rfm_segments.png)

* **Geographic concentration:** Top 3 customer states capture **`{top3_state_share:.1f}%`** of delivered GMV, led by **`{top_state['customer_state']}`** (`{top_state['gmv_share_pct']:.1f}%` share, `{top_state['late_rate_pct']:.1f}%` late). Among states with >=500 delivered orders, **`{worst_state['customer_state']}`** shows the highest late rate (**`{worst_state['late_rate_pct']:.1f}%`**).
* **Category Pareto (ABC):** Only **`{tier_a_cats}` of `{total_cats}`** categories drive the core ~80% of GMV (`Tier A`), led by {top3_cats}. Among high-volume categories (>=500 orders), **`{worst_cat['category_en']}`** posts the highest late rate (**`{worst_cat['late_rate_pct']:.1f}%`**).
* **One-time buyer reality:** Only **`{repeat_buyer_pct:.2f}%`** (`{repeat_buyers:,}`) of delivered buyers placed 2+ orders, generating **`{repeat_rev_pct:.2f}%`** of total delivered revenue. The largest revenue segment is **`{top_rfm_row['rfm_segment']}`** (`{top_rfm_row['revenue_share_pct']:.1f}%` of revenue, `{top_rfm_row['buyer_share_pct']:.1f}%` of buyers).
* **Cohort retention:** Median Month-1 retention across cohorts with >=100 buyers is **`{fmt_pct(m1_median, 2)}`** (highest cohort Month-1: **`{fmt_pct(m1_max, 2)}`**).

### 4. Seller Acquisition Funnel ROI (Marketing -> Delivered GMV)
![Seller Acquisition Funnel ROI](reports/charts/04_funnel_channel_roi.png)

* **Volume != yield:** **`{top_mql_channel['origin']}`** leads raw named MQL volume (**`{fmt_int(top_mql_channel['total_mqls'])}`** leads), while **`{top_gmv_channel['origin']}`** delivers the highest total named-channel GMV (**`{fmt_brl(top_gmv_channel['delivered_gmv_brl'])}`**) and **`{top_yield_channel['origin']}`** leads **GMV per closed deal** (**`{fmt_brl(top_yield_channel['avg_gmv_per_closed_deal'])}`**).
* **SLA watch-out:** Among reliable named channels with >=20 delivered orders, **`{worst_sla_channel['origin']}`** carries the highest late-delivery rate (**`{worst_sla_channel['late_delivery_rate_pct']:.1f}%`**).

{funnel_tbl}

---

## Automated Data-Quality & SQL Trap Audits (`02_quality_checks`)

{audit_summary_tbl}

---

## Actionable Recommendations

1. **Tighten carrier SLAs & cushion estimates in worst corridors:** Prioritize delivery reliability monitoring in **`{worst_state['customer_state']}`** (`{worst_state['late_rate_pct']:.1f}%` late) and high-volume **`{worst_cat['category_en']}`** (`{worst_cat['late_rate_pct']:.1f}%` late)—preventing `Late (15+ days)` breaches stops the steepest 1-star rating erosion.
2. **Optimize seller acquisition spend on activated GMV, not MQL volume:** Rebalance SDR effort and channel spend toward high-yield sources like **`{top_yield_channel['origin']}`** (`{fmt_brl(top_yield_channel['avg_gmv_per_closed_deal'])}` GMV/deal), while enforcing onboarding SLA guardrails on channels trending above target late rates (`{worst_sla_channel['origin']}`).
3. **Shift retention budget toward post-delivery repeat conversion:** With **`{repeat_buyer_pct:.2f}%`** repeat buyers and median Month-1 retention of **`{fmt_pct(m1_median, 2)}`**, deploy targeted first-to-second-order incentives specifically to recent on-time one-time buyers instead of blanket discounts.

---

## Limitations & Caveats

* **Historical snapshot:** Covers the 2016-2018 Olist marketplace window; use the SQL pipeline pattern on live transactional feeds before making 2026+ capital commitments.
* **No cost, margin, or ad-spend data:** GMV does not capture marketplace take rates, payment fees, seller CAC, or freight subsidies, so channel rankings reflect **revenue yield**, not net ROI or profit.
* **Funnel observation truncation:** `closed_deals` span up to mid-2018 while orders end shortly after—recently onboarded sellers naturally had less time to accumulate orders (biasing down late-cohort activation and GMV/deal).
* **Review & SLA coverage:** Delay-bucket metrics include only delivered orders with non-null delivery/estimated timestamps; review metrics reflect only orders where buyers submitted a score.

---

## Repository Structure

{FENCE}text
Project 2 Olist SQL Analytics/
|-- data/raw/                         # 11 Kaggle CSVs (gitignored)
|-- reports/
|   |-- 00_data_quality_audit.csv     # Verified SQL quality audit export
|   |-- 01..07_*.csv                  # Analysis query outputs
|   `-- charts/                       # 4 generated PNG visuals
|-- sql/
|   |-- 00_setup/
|   |   `-- 01_create_raw_tables.sql  # raw, staging & mart schemas + 11 tables
|   |-- 01_staging/
|   |   `-- 01_staging_views.sql      # Cleaning, typo fixes & dedup views
|   |-- 02_quality_checks/
|   |   `-- 01_data_quality_audit.sql # Keys, fan-out traps & funnel bridge audit
|   |-- 03_marts/
|   |   `-- 01_build_marts.sql        # 5 indexed analytical mart tables
|   `-- 04_analysis/
|       `-- 01..07_*.sql              # 7 modular business queries (CTEs/windows)
|-- src/
|   |-- load_to_postgres.py           # Idempotent Python PostgreSQL bulk loader
|   |-- run_sql.py                    # Cross-platform SQL file runner
|   |-- export_analysis.py            # Exports audit + 7 queries to reports/
|   |-- plot_charts.py                # Builds 4 PNG charts from reports/
|   `-- build_readme.py               # Auto-generates this verified README.md
|-- tests/
|   `-- test_pipeline_outputs.py      # unittest checks on all exports & charts
`-- requirements.txt
{FENCE}

## How to Reproduce

{FENCE}bash
pip install -r requirements.txt
# Place the 11 Kaggle CSVs (brazilian-ecommerce + marketing-funnel-olist) in data/raw/
python src/load_to_postgres.py
python src/run_sql.py sql/01_staging/01_staging_views.sql
python src/run_sql.py sql/03_marts/01_build_marts.sql
python src/export_analysis.py
python src/plot_charts.py
python src/build_readme.py
python -m unittest discover -s tests -v
{FENCE}
"""

    README_PATH.write_text(readme, encoding="utf-8", newline="\n")
    print(f"Wrote verified README.md ({len(readme):,} chars)")
    print(
        f"Headline check -> Orders: {delivered_orders:,} | GMV: {fmt_brl(total_gmv)} | "
        f"Late: {overall_late_pct:.2f}% | Funnel GMV: {fmt_brl(total_funnel_gmv)} | Fails: {audit_fails}"
    )


if __name__ == "__main__":
    main()
