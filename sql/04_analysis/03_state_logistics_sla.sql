-- Q3: Customer State Logistics SLA, Freight Burden & Revenue Concentration

WITH state_agg AS (
    SELECT
        customer_state,
        COUNT(*) AS delivered_orders,
        ROUND(SUM(gmv_price_brl)::numeric, 2) AS gmv_brl,
        ROUND(SUM(freight_total_brl)::numeric, 2) AS freight_total_brl,
        ROUND(SUM(order_items_total_brl)::numeric, 2) AS total_with_freight_brl,
        ROUND(AVG(freight_total_brl)::numeric, 2) AS avg_freight_brl,
        ROUND(
            (PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY actual_delivery_days))::numeric,
            1
        ) AS median_delivery_days,
        ROUND(
            (PERCENTILE_CONT(0.9) WITHIN GROUP (ORDER BY actual_delivery_days))::numeric,
            1
        ) AS p90_delivery_days,
        ROUND(
            (COUNT(*) FILTER (WHERE is_late_delivery)::numeric
             / NULLIF(COUNT(*) FILTER (WHERE is_late_delivery IS NOT NULL), 0)) * 100.0,
            2
        ) AS late_rate_pct,
        ROUND(AVG(review_score)::numeric, 2) AS avg_review_score
    FROM mart.order_summary
    WHERE is_delivered
    GROUP BY customer_state
)
SELECT
    RANK() OVER (ORDER BY gmv_brl DESC) AS gmv_rank,
    customer_state,
    delivered_orders,
    gmv_brl,
    ROUND((gmv_brl / NULLIF(SUM(gmv_brl) OVER (), 0)) * 100.0, 2) AS gmv_share_pct,
    avg_freight_brl,
    ROUND((freight_total_brl / NULLIF(total_with_freight_brl, 0)) * 100.0, 2) AS freight_share_pct,
    median_delivery_days,
    p90_delivery_days,
    late_rate_pct,
    avg_review_score
FROM state_agg
ORDER BY gmv_rank;
