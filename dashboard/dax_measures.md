# Power BI DAX Measures — Olist Executive Dashboard

All measures live in `mart_order_summary` and query `mart_order_summary` and `mart_funnel_channel_performance` (exported from PostgreSQL `mart.*` tables).

- **Delivered Orders:** `CALCULATE(DISTINCTCOUNT(mart_order_summary[order_id]), mart_order_summary[is_delivered] = TRUE())`
- **Delivered Orders (Label):** `FORMAT([Delivered Orders], "#,##0")`
- **Delivered GMV (BRL):** `CALCULATE(SUM(mart_order_summary[gmv_price_brl]), mart_order_summary[is_delivered] = TRUE())`
- **Delivered GMV (Label):** `VAR Val = [Delivered GMV (BRL)] RETURN IF(Val >= 1000000, "R$ " & FORMAT(Val / 1000000, "0.00") & "M", "R$ " & FORMAT(Val, "#,##0"))`
- **Total Delivered Value (BRL):** `CALCULATE(SUM(mart_order_summary[order_items_total_brl]), mart_order_summary[is_delivered] = TRUE())`
- **AOV (BRL):** `DIVIDE([Total Delivered Value (BRL)], [Delivered Orders])`
- **SLA-Tracked Orders:** `CALCULATE(COUNTROWS(mart_order_summary), mart_order_summary[is_delivered] = TRUE(), NOT(ISBLANK(mart_order_summary[is_late_delivery])))`
- **Late Orders:** `CALCULATE(COUNTROWS(mart_order_summary), mart_order_summary[is_delivered] = TRUE(), mart_order_summary[is_late_delivery] = TRUE())`
- **Late Delivery %:** `DIVIDE([Late Orders], [SLA-Tracked Orders])`
- **Avg Review (SLA-Tracked):** `CALCULATE(AVERAGE(mart_order_summary[review_score]), mart_order_summary[is_delivered] = TRUE(), NOT(ISBLANK(mart_order_summary[is_late_delivery])), NOT(ISBLANK(mart_order_summary[review_score])))`
- **1-Star Review %:** `VAR Reviewed = CALCULATE(COUNTROWS(mart_order_summary), mart_order_summary[is_delivered] = TRUE(), NOT(ISBLANK(mart_order_summary[review_score]))) VAR OneStar = CALCULATE(COUNTROWS(mart_order_summary), mart_order_summary[is_delivered] = TRUE(), mart_order_summary[review_score] = 1) RETURN DIVIDE(OneStar, Reviewed)`
- **Funnel GMV per Deal:** `DIVIDE(SUM(mart_funnel_channel_performance[delivered_gmv_brl]), SUM(mart_funnel_channel_performance[closed_deals]))`
