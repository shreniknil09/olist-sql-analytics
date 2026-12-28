# Olist E-Commerce & Seller Acquisition Funnel — PostgreSQL Analytics

![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Layered%20SQL-336791?style=for-the-badge&logo=postgresql&logoColor=white)
![Python](https://img.shields.io/badge/Python-Pipeline%20%26%20Charts-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Testing](https://img.shields.io/badge/unittest-Output%20Checks-0F766E?style=for-the-badge)

An end-to-end **production-style PostgreSQL analytics project** connecting **two Olist datasets** (Core Brazilian E-Commerce + Marketing Funnel) through a **`raw` -> `staging` -> `mart`** architecture to answer one executive question:

> **Which seller acquisition channels bring in sellers who drive real GMV and hit delivery SLAs, where are late deliveries eroding ratings, and how should retention efforts target buyers?**

---

## Key Verified KPI Snapshot

| Metric | Verified Value |
| --- | --- |
| Delivered Orders | 96,478 |
| Unique Delivered Buyers (`customer_unique_id`) | 93,358 |
| Delivered Product GMV (excl. freight) | R$ 13,221,498 |
| Total Delivered Value (incl. freight) | R$ 15,419,774 |
| Weighted AOV (incl. freight) | R$ 159.83 |
| Overall Late Delivery Rate (`delay_days > 0`) | 6.77% |
| Weighted Avg Review Score (SLA-tracked) | 4.15 / 5 |
| Repeat Buyer Share (2+ delivered orders) | 3.00% (2,801 buyers) |
| Marketing Funnel (`mql` -> `closed_deals` -> active) | 8,000 -> 842 -> 376 |
| Funnel-Acquired Seller Delivered GMV | R$ 664,858 |

---

## Layered Architecture (`raw` -> `staging` -> `mart`)

Instead of piling ad-hoc queries onto raw CSVs, this project models the database like a real analytics engineering team—preventing `order_items x order_payments` fan-out bugs, fixing raw column spelling typos (`product_name_lenght`), comparing `DATE`s instead of midnight timestamps for SLA delays, deduping multiple reviews per order via `ROW_NUMBER()`, and linking `customer_unique_id` for true repeat-buyer metrics.

```mermaid
flowchart LR
    A["11 Raw CSVs<br/>(9 E-Commerce + 2 Funnel)"] --> B["raw schema<br/>(Unmodified landing tables)"]
    B --> C["staging schema<br/>(Cleaned views, typo fixes,<br/>dedup flags, median geo)"]
    C --> D["02_quality_checks<br/>(Key, fan-out & bridge audit)"]
    C --> E["mart schema<br/>(5 indexed analytical tables)"]
    E --> F["04_analysis<br/>(7 modular SQL queries)"]
    F --> G["reports/ CSVs & Charts"]
```

* **`mart.order_summary`** — exact 1-row-per-order grain (pre-aggregated items/payments, `DISTINCT ON` primary payment, latest review only).
* **`mart.seller_performance`** — bridges `staging.sellers` with `staging.closed_deals` and `staging.mql` at `seller_order` grain, tracking `days_to_first_order`.
* **`mart.customer_rfm`** — buyer-level RFM on `customer_unique_id` using explicit frequency buckets (avoids arbitrary `NTILE(5)` ties across 1-order buyers).
* **`mart.cohort_retention`** — monthly acquisition cohorts and delivered retention rates.
* **`mart.funnel_channel_performance`** — additive channel rollup from MQLs through activated sellers, delivered GMV, weighted late rates, and weighted review scores.

---

## Visual Highlights & Findings

### 1. Monthly Revenue Growth & Peak Demand
![Monthly Delivered GMV and 3-Month Rolling Trend](reports/charts/01_revenue_mom_trend.png)

* **Peak full month:** **`2017-11-01`** generated **`R$ 987,765`** across **`7,289`** delivered orders (`month_coverage`: `30/30`). Partial boundary months are shaded gray so they are never misread as growth drops.

### 2. Delivery SLA Breach Cost (Ratings & 1-Star Surge)
![Delivery SLA vs Review Score and 1-Star Rate](reports/charts/02_delivery_sla_reviews.png)

* **On-time/early vs. late gap:** On-time/early orders average **`4.29/5`** vs. **`2.27/5`** when late (`6.77%` of `96,470` SLA-tracked delivered orders arrive late).
* **Severe delay penalty:** **`Late (15+ days)`** orders drop to **1.72/5** with **69.0% 1-star reviews** vs. **4.30/5** and **6.5% 1-star** when **`Early (>3 days)`**.

| Delay Bucket | Orders | Share % | Avg Days | Avg Review | 1-Star % | 5-Star % |
| --- | --- | --- | --- | --- | --- | --- |
| Early (>3 days) | 83,901 | 87.0% | 10.6 | 4.30 | 6.5% | 62.9% |
| Early (1-3 days) | 4,743 | 4.9% | 15.9 | 4.13 | 8.0% | 55.1% |
| On Time (0 days) | 1,292 | 1.3% | 19.2 | 4.03 | 8.5% | 50.6% |
| Late (1-3 days) | 1,870 | 1.9% | 23.3 | 3.29 | 25.1% | 33.1% |
| Late (4-7 days) | 1,802 | 1.9% | 28.2 | 2.10 | 58.6% | 14.1% |
| Late (8-14 days) | 1,478 | 1.5% | 35.0 | 1.67 | 70.6% | 6.8% |
| Late (15+ days) | 1,384 | 1.4% | 54.6 | 1.72 | 69.0% | 7.2% |

### 3. Geography, Category Pareto (80/20) & Buyer Retention
![RFM Buyer Segments Share Comparison](reports/charts/03_rfm_segments.png)

* **Geographic concentration:** Top 3 customer states capture **`63.4%`** of delivered GMV, led by **`SP`** (`38.3%` share, `4.5%` late). Among states with >=500 delivered orders, **`MA`** shows the highest late rate (**`17.4%`**).
* **Category Pareto (ABC):** Only **`18` of `74`** categories drive the core ~80% of GMV (`Tier A`), led by `health_beauty` (9.3%), `watches_gifts` (8.8%), `bed_bath_table` (7.7%). Among high-volume categories (>=500 orders), **`office_furniture`** posts the highest late rate (**`8.1%`**).
* **One-time buyer reality:** Only **`3.00%`** (`2,801`) of delivered buyers placed 2+ orders, generating **`5.61%`** of total delivered revenue. The largest revenue segment is **`Recent High-Value (One-Time)`** (`28.2%` of revenue, `15.4%` of buyers).
* **Cohort retention:** Median Month-1 retention across cohorts with >=100 buyers is **`0.49%`** (highest cohort Month-1: **`0.72%`**).

### 4. Seller Acquisition Funnel ROI (Marketing -> Delivered GMV)
![Seller Acquisition Funnel ROI](reports/charts/04_funnel_channel_roi.png)

* **Volume != yield:** **`organic_search`** leads raw named MQL volume (**`2,296`** leads), while **`organic_search`** delivers the highest total named-channel GMV (**`R$ 204,510`**) and **`other`** leads **GMV per closed deal** (**`R$ 1,694`**).
* **SLA watch-out:** Among reliable named channels with >=20 delivered orders, **`other`** carries the highest late-delivery rate (**`11.6%`**).

| Channel (`origin`) | MQLs | Deals | MQL->Deal % | Active Sellers | Delivered GMV | GMV / Deal | Late % | Review |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| unknown | 1,159 | 193 | 16.6% | 84 | R$ 210,894 | R$ 1,093 | 8.0% | 4.16 |
| organic_search | 2,296 | 271 | 11.8% | 111 | R$ 204,510 | R$ 755 | 3.1% | 4.39 |
| paid_search | 1,586 | 195 | 12.3% | 100 | R$ 151,444 | R$ 777 | 5.0% | 4.32 |
| social | 1,350 | 75 | 5.6% | 31 | R$ 43,394 | R$ 579 | 5.1% | 4.30 |
| direct_traffic | 499 | 56 | 11.2% | 31 | R$ 21,853 | R$ 390 | 6.3% | 4.13 |
| referral | 284 | 24 | 8.4% | 9 | R$ 16,578 | R$ 691 | 0.0% | 4.40 |
| email | 493 | 15 | 3.0% | 6 | R$ 8,485 | R$ 566 | 4.5% | 4.48 |
| other | 150 | 4 | 2.7% | 2 | R$ 6,777 | R$ 1,694 | 11.6% | 3.81 |
| display | 118 | 6 | 5.1% | 2 | R$ 923 | R$ 154 | 0.0% | 3.71 |

---

## Automated Data-Quality & SQL Trap Audits (`02_quality_checks`)

| Data-Quality / Trap Audit Check | Result |
| --- | --- |
| Audit `FAIL` checks / `WARN` checks | 0 FAIL | 6 WARN |
| Orders purchase date range | 2016-09-04 to 2018-10-17 |
| MQL first contact date range | 2017-06-14 to 2018-05-31 |
| Closed deals won date range | 2017-12-05 to 2018-11-14 |
| Naive `order_items x order_payments` fan-out rows avoided | 4,951 |
| Orders with `>1` item row / `>1` distinct seller | 9,803 / 1,278 |
| Extra review rows (`>1` review per order) | 551 |
| `closed_deals` matching `raw.mql` / `raw.sellers` | 842 / 380 |
| `closed_deals` sellers with >=1 delivered order | 376 |
| Products missing English translation / blank category | 13 / 610 |

---

## Actionable Recommendations

1. **Tighten carrier SLAs & cushion estimates in worst corridors:** Prioritize delivery reliability monitoring in **`MA`** (`17.4%` late) and high-volume **`office_furniture`** (`8.1%` late)—preventing `Late (15+ days)` breaches stops the steepest 1-star rating erosion.
2. **Optimize seller acquisition spend on activated GMV, not MQL volume:** Rebalance SDR effort and channel spend toward high-yield sources like **`other`** (`R$ 1,694` GMV/deal), while enforcing onboarding SLA guardrails on channels trending above target late rates (`other`).
3. **Shift retention budget toward post-delivery repeat conversion:** With **`3.00%`** repeat buyers and median Month-1 retention of **`0.49%`**, deploy targeted first-to-second-order incentives specifically to recent on-time one-time buyers instead of blanket discounts.

---

## Limitations & Caveats

* **Historical snapshot:** Covers the 2016-2018 Olist marketplace window; use the SQL pipeline pattern on live transactional feeds before making 2026+ capital commitments.
* **No cost, margin, or ad-spend data:** GMV does not capture marketplace take rates, payment fees, seller CAC, or freight subsidies, so channel rankings reflect **revenue yield**, not net ROI or profit.
* **Funnel observation truncation:** `closed_deals` span up to mid-2018 while orders end shortly after—recently onboarded sellers naturally had less time to accumulate orders (biasing down late-cohort activation and GMV/deal).
* **Review & SLA coverage:** Delay-bucket metrics include only delivered orders with non-null delivery/estimated timestamps; review metrics reflect only orders where buyers submitted a score.

---

## Repository Structure

```text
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
```

## How to Reproduce

```bash
pip install -r requirements.txt
# Place the 11 Kaggle CSVs (brazilian-ecommerce + marketing-funnel-olist) in data/raw/
python src/load_to_postgres.py
python src/run_sql.py sql/01_staging/01_staging_views.sql
python src/run_sql.py sql/03_marts/01_build_marts.sql
python src/export_analysis.py
python src/plot_charts.py
python src/build_readme.py
python -m unittest discover -s tests -v
```

## Live Interactive Dashboard

- **Streamlit Companion App:** [Launch Olist Executive Dashboard](https://olist-sql-analytics-vwoncvcoz6wjlj7ty9krob.streamlit.app/) *(interactive `PostgreSQL -> CSV.gz -> Streamlit + Plotly` mirror of the Power BI report below ? 96,478 orders, R$ 13.22M GMV, live Month / State / Payment Type filters, and state SLA CSV export)*

## Executive Power BI Dashboard

An interactive, single-page **16:9 Power BI executive dashboard** built directly over the PostgreSQL `mart` layer (`mart.order_summary` and `mart.funnel_channel_performance`), designed around a three-color semantic hierarchy: **Deep Navy (`#0F172A`)** for structure, **Growth Teal (`#0F766E`)** for healthy revenue/on-time performance, and **Risk Coral (`#DC2626`)** for SLA breaches.

### Unfiltered Executive Overview
![Olist Executive Dashboard — Overview](dashboard/executive_overview.png)

### Interactive SLA Drill-Down (`STATE = MA`)
Filtering to **Maranhão (`MA`)** dynamically recalculates KPI cards and Charts 1–3 to highlight elevated regional late-delivery rates, while keeping the seller funnel channel chart as a full-period rollup.
![Olist Executive Dashboard — State Filtered to MA](dashboard/state_filtered_view.png)

### Verified Executive KPIs
| KPI | Unfiltered Value | Notes |
| :--- | :---: | :--- |
| **Delivered Orders** | `96,478` | Distinct delivered orders (`is_delivered = TRUE`) |
| **Delivered GMV (BRL)** | `R$ 13.22M` | `13,221,498` BRL product GMV (auto-formats to exact BRL below 1M when filtered) |
| **AOV (BRL)** | `159.83` | `order_items_total_brl / Delivered Orders` |
| **Late Delivery %** | `6.77%` | Share of SLA-tracked delivered orders arriving past estimated date |
| **Avg Review (SLA-Tracked)** | `4.16` | Direct row-level DAX `AVERAGE()` over SLA-tracked delivered orders with reviews (out of 5) |

### Key Analytical Takeaways Surfaced by the Dashboard
- **Peak vs. SLA Stress:** Monthly delivered GMV peaks in **Nov 2017 (`R$ 987,765` · `7,289` orders)**, while cross-filtering **March 2018** surfaces a clear logistics stress window (`7,003` orders, `R$ 953,356` GMV, **`18.96%` late**, **`3.81`** average review).
- **10× Jump in 1-Star Reviews on Severe Delays:** Early deliveries (`>3 days early`) record just **`6.5%`** 1-star reviews (`Early 1–3d`: `7.9%`, `On Time`: `8.5%`), climbing sharply to **`25.1%`** (`Late 1–3d`), **`58.6%`** (`Late 4–7d`), **`70.6%`** (`Late 8–14d`), and **`69.0%`** (`Late 15+ days`, **`1.72/5`** average review).
- **Geographic Concentration & Corridor Risk:** The top 3 states (**`SP`: `R$ 5.07M`**, **`RJ`: `R$ 1.76M`**, **`MG`: `R$ 1.55M`**) capture **`63.4%`** of delivered GMV, with **`SP`** leading (`38.3%` share, **`4.5%`** late) while **`RS`** (`R$ 0.73M`) and **`PR`** (`R$ 0.67M`) follow.
- **Seller Funnel Attribution:** Among channels with `100+` MQLs, **`organic_search`** leads attributed channels at **`R$ 204.5K`** GMV (`2,296` MQLs), followed by **`paid_search`** (`R$ 151.4K`) and **`social`** (`R$ 43.4K`). Unattributed **`unknown`** leads (`R$ 210.9K`) are styled in muted gray so they are never mistaken for a spendable marketing channel.

### Dashboard Architecture & Assets
- [`dashboard/olist_executive_dashboard.pbix`](dashboard/olist_executive_dashboard.pbix) — Complete interactive Power BI workbook (3 header slicers: `MONTH`, `STATE`, `PAYMENT TYPE`)
- [`dashboard/dax_measures.md`](dashboard/dax_measures.md) — Full DAX measure definitions (including dynamic `FORMAT()` display label measures)
- [`dashboard/olist_theme.json`](dashboard/olist_theme.json) — Custom JSON color & typography theme
- `src/export_marts_for_bi.py` — Reproducible export script bridging PostgreSQL `mart.*` tables to Power BI (raw CSV exports excluded via `.gitignore`)