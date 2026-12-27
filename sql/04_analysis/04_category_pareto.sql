-- Q4: Product Category Pareto (80/20 ABC Tiering) with Order-Grain SLA & Reviews
-- Aggregates to (category_en, order_id) first so multi-item orders never double-count late rates or reviews.

WITH cat_order AS (
    SELECT
        COALESCE(p.category_en, 'unknown') AS category_en,
        oi.order_id,
        COUNT(*) AS item_count,
        SUM(oi.price)::numeric(12, 2) AS cat_gmv_brl,
        SUM(oi.freight_value)::numeric(12, 2) AS cat_freight_brl,
        BOOL_OR(o.is_late_delivery) AS is_late_delivery,
        MAX(o.review_score) AS review_score
    FROM staging.order_items oi
    JOIN mart.order_summary o
        ON o.order_id = oi.order_id
    LEFT JOIN staging.products p
        ON p.product_id = oi.product_id
    WHERE o.is_delivered
    GROUP BY COALESCE(p.category_en, 'unknown'), oi.order_id
),
cat_agg AS (
    SELECT
        category_en,
        COUNT(*) AS orders,
        SUM(item_count) AS items_sold,
        ROUND(SUM(cat_gmv_brl)::numeric, 2) AS gmv_brl,
        ROUND(SUM(cat_freight_brl)::numeric, 2) AS freight_brl,
        ROUND(
            (SUM(cat_freight_brl) / NULLIF(SUM(cat_gmv_brl + cat_freight_brl), 0)) * 100.0,
            2
        ) AS freight_share_pct,
        ROUND(
            (COUNT(*) FILTER (WHERE is_late_delivery)::numeric
             / NULLIF(COUNT(*) FILTER (WHERE is_late_delivery IS NOT NULL), 0)) * 100.0,
            2
        ) AS late_rate_pct,
        ROUND(AVG(review_score)::numeric, 2) AS avg_review_score
    FROM cat_order
    GROUP BY category_en
),
pareto AS (
    SELECT
        *,
        SUM(gmv_brl) OVER (
            ORDER BY gmv_brl DESC, category_en
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS cum_gmv_brl,
        SUM(gmv_brl) OVER () AS total_gmv_brl
    FROM cat_agg
)
SELECT
    RANK() OVER (ORDER BY gmv_brl DESC, category_en) AS gmv_rank,
    category_en,
    orders,
    items_sold,
    gmv_brl,
    ROUND((gmv_brl / NULLIF(total_gmv_brl, 0)) * 100.0, 2) AS gmv_share_pct,
    ROUND((cum_gmv_brl / NULLIF(total_gmv_brl, 0)) * 100.0, 2) AS cum_gmv_share_pct,
    CASE
        WHEN ((cum_gmv_brl - gmv_brl) / NULLIF(total_gmv_brl, 0)) < 0.80 THEN 'A (Core 80%)'
        WHEN ((cum_gmv_brl - gmv_brl) / NULLIF(total_gmv_brl, 0)) < 0.95 THEN 'B (Mid 15%)'
        ELSE 'C (Tail 5%)'
    END AS abc_tier,
    freight_share_pct,
    late_rate_pct,
    avg_review_score
FROM pareto
ORDER BY gmv_rank;
