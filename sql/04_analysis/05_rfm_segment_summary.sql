-- Q5: Buyer-Level RFM Segment Distribution, Revenue Contribution & SLA Exposure

WITH seg AS (
    SELECT
        rfm_segment,
        COUNT(*) AS buyers,
        ROUND(SUM(monetary_total_brl)::numeric, 2) AS total_revenue_brl,
        ROUND(AVG(recency_days)::numeric, 1) AS avg_recency_days,
        ROUND(AVG(frequency)::numeric, 2) AS avg_frequency,
        ROUND(AVG(monetary_total_brl)::numeric, 2) AS avg_monetary_brl,
        ROUND(AVG(avg_review_score)::numeric, 2) AS avg_review_score,
        ROUND(
            (COUNT(*) FILTER (WHERE late_orders > 0)::numeric
             / NULLIF(COUNT(*), 0)) * 100.0,
            2
        ) AS buyers_with_late_order_pct
    FROM mart.customer_rfm
    GROUP BY rfm_segment
)
SELECT
    rfm_segment,
    buyers,
    ROUND((buyers::numeric / NULLIF(SUM(buyers) OVER (), 0)) * 100.0, 2) AS buyer_share_pct,
    total_revenue_brl,
    ROUND((total_revenue_brl / NULLIF(SUM(total_revenue_brl) OVER (), 0)) * 100.0, 2) AS revenue_share_pct,
    avg_recency_days,
    avg_frequency,
    avg_monetary_brl,
    buyers_with_late_order_pct,
    avg_review_score
FROM seg
ORDER BY total_revenue_brl DESC;
