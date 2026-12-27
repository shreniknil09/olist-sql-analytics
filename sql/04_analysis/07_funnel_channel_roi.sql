-- Q7: Seller Acquisition Funnel -> Delivered GMV & Delivery SLA by Marketing Channel
-- Distinguishes raw MQL volume channels from high-yield, SLA-reliable seller sources.

SELECT
    origin,
    total_mqls,
    closed_deals,
    mql_to_deal_pct,
    activated_sellers,
    deal_to_active_pct,
    avg_days_to_close,
    avg_days_to_first_order,
    delivered_orders,
    delivered_gmv_brl,
    ROUND(
        (delivered_gmv_brl / NULLIF(SUM(delivered_gmv_brl) OVER (), 0)) * 100.0,
        2
    ) AS gmv_share_pct,
    avg_gmv_per_closed_deal,
    avg_gmv_per_active_seller,
    late_delivery_rate_pct,
    avg_review_score_weighted,
    CASE
        WHEN total_mqls >= 100 THEN 'Reliable (>=100 MQLs)'
        ELSE 'Small Sample (<100 MQLs)'
    END AS sample_flag
FROM mart.funnel_channel_performance
ORDER BY delivered_gmv_brl DESC, total_mqls DESC;
