-- Q2: Delivery SLA Breach Cost — How Review Scores & 1-Star Rates Shift by Delay Bucket

WITH bucketed AS (
    SELECT
        delivery_delay_bucket,
        COUNT(*) AS delivered_orders,
        COUNT(review_score) AS reviewed_orders,
        ROUND(AVG(actual_delivery_days)::numeric, 1) AS avg_actual_days,
        ROUND(AVG(review_score)::numeric, 2) AS avg_review_score,
        ROUND(
            (COUNT(*) FILTER (WHERE review_score = 1)::numeric
             / NULLIF(COUNT(review_score), 0)) * 100.0,
            2
        ) AS pct_1_star,
        ROUND(
            (COUNT(*) FILTER (WHERE review_score = 5)::numeric
             / NULLIF(COUNT(review_score), 0)) * 100.0,
            2
        ) AS pct_5_star
    FROM mart.order_summary
    WHERE is_delivered
      AND delay_days IS NOT NULL
    GROUP BY delivery_delay_bucket
)
SELECT
    delivery_delay_bucket,
    delivered_orders,
    ROUND((delivered_orders::numeric / NULLIF(SUM(delivered_orders) OVER (), 0)) * 100.0, 2) AS order_share_pct,
    reviewed_orders,
    avg_actual_days,
    avg_review_score,
    pct_1_star,
    pct_5_star
FROM bucketed
ORDER BY CASE delivery_delay_bucket
    WHEN 'Early (>3 days)' THEN 1
    WHEN 'Early (1-3 days)' THEN 2
    WHEN 'On Time (0 days)' THEN 3
    WHEN 'Late (1-3 days)' THEN 4
    WHEN 'Late (4-7 days)' THEN 5
    WHEN 'Late (8-14 days)' THEN 6
    WHEN 'Late (15+ days)' THEN 7
    ELSE 8
END;
