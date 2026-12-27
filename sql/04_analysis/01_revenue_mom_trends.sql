-- Q1: Monthly GMV, AOV, MoM Growth, 3-Month Rolling Average & Cumulative Revenue
-- Uses active_days_in_month vs. days_in_month to flag partial boundary months objectively.

WITH monthly AS (
    SELECT
        purchase_month,
        COUNT(DISTINCT order_purchase_timestamp::date) AS active_days,
        EXTRACT(DAY FROM (purchase_month + INTERVAL '1 month - 1 day'))::int AS days_in_month,
        COUNT(*) AS delivered_orders,
        ROUND(SUM(gmv_price_brl)::numeric, 2) AS gmv_brl,
        ROUND(SUM(order_items_total_brl)::numeric, 2) AS total_with_freight_brl,
        ROUND(AVG(order_items_total_brl)::numeric, 2) AS aov_brl,
        ROUND(AVG(review_score)::numeric, 2) AS avg_review_score,
        ROUND(
            (COUNT(*) FILTER (WHERE is_late_delivery)::numeric
             / NULLIF(COUNT(*) FILTER (WHERE is_late_delivery IS NOT NULL), 0)) * 100.0,
            2
        ) AS late_rate_pct
    FROM mart.order_summary
    WHERE is_delivered
    GROUP BY purchase_month
)
SELECT
    purchase_month,
    active_days || '/' || days_in_month AS month_coverage,
    delivered_orders,
    gmv_brl,
    total_with_freight_brl,
    aov_brl,
    ROUND(
        ((gmv_brl - LAG(gmv_brl) OVER (ORDER BY purchase_month))
         / NULLIF(LAG(gmv_brl) OVER (ORDER BY purchase_month), 0)) * 100.0,
        2
    ) AS mom_gmv_growth_pct,
    ROUND(
        AVG(gmv_brl) OVER (
            ORDER BY purchase_month
            ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
        )::numeric,
        2
    ) AS rolling_3m_gmv_brl,
    ROUND(
        SUM(gmv_brl) OVER (
            ORDER BY purchase_month
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        )::numeric,
        2
    ) AS cumulative_gmv_brl,
    late_rate_pct,
    avg_review_score
FROM monthly
ORDER BY purchase_month;
