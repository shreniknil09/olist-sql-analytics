-- Project 2: Olist E-Commerce + Marketing Funnel Analytics
-- Layer 3: Business-ready analytical mart tables (idempotent rebuild)

-- ── 1. Order-grain fact table (eliminates multi-item/payment/review fan-out) ─
DROP TABLE IF EXISTS mart.order_summary CASCADE;

CREATE TABLE mart.order_summary AS
WITH items_agg AS (
    SELECT
        order_id,
        COUNT(*) AS item_count,
        COUNT(DISTINCT seller_id) AS distinct_sellers,
        COUNT(DISTINCT product_id) AS distinct_products,
        SUM(price)::numeric(12, 2) AS gmv_price_brl,
        SUM(freight_value)::numeric(12, 2) AS freight_total_brl,
        SUM(item_total_value)::numeric(12, 2) AS order_items_total_brl
    FROM staging.order_items
    GROUP BY order_id
),
payments_agg AS (
    SELECT
        order_id,
        COUNT(*) AS payment_rows,
        SUM(payment_value)::numeric(12, 2) AS payment_total_brl,
        MAX(payment_installments) AS max_installments
    FROM staging.order_payments
    GROUP BY order_id
),
primary_payment AS (
    SELECT DISTINCT ON (order_id)
        order_id,
        payment_type AS primary_payment_type
    FROM staging.order_payments
    ORDER BY order_id, payment_value DESC NULLS LAST, payment_sequential ASC
),
latest_review AS (
    SELECT
        order_id,
        review_score,
        has_comment,
        review_creation_date
    FROM staging.order_reviews
    WHERE is_latest_order_review = TRUE
)
SELECT
    o.order_id,
    o.customer_id,
    c.customer_unique_id,
    c.customer_city,
    c.customer_state,
    o.order_status,
    o.is_delivered,
    o.order_purchase_timestamp,
    o.purchase_month,
    o.order_approved_at,
    o.order_delivered_carrier_date,
    o.order_delivered_customer_date,
    o.order_estimated_delivery_date,
    o.actual_delivery_days,
    o.estimated_delivery_days,
    o.delay_days,
    o.is_late_delivery,
    CASE
        WHEN NOT o.is_delivered OR o.delay_days IS NULL THEN 'Not Delivered / Missing Date'
        WHEN o.delay_days < -3 THEN 'Early (>3 days)'
        WHEN o.delay_days BETWEEN -3 AND -1 THEN 'Early (1-3 days)'
        WHEN o.delay_days = 0 THEN 'On Time (0 days)'
        WHEN o.delay_days BETWEEN 1 AND 3 THEN 'Late (1-3 days)'
        WHEN o.delay_days BETWEEN 4 AND 7 THEN 'Late (4-7 days)'
        WHEN o.delay_days BETWEEN 8 AND 14 THEN 'Late (8-14 days)'
        ELSE 'Late (15+ days)'
    END AS delivery_delay_bucket,
    COALESCE(ia.item_count, 0) AS item_count,
    COALESCE(ia.distinct_sellers, 0) AS distinct_sellers,
    COALESCE(ia.distinct_products, 0) AS distinct_products,
    COALESCE(ia.gmv_price_brl, 0)::numeric(12, 2) AS gmv_price_brl,
    COALESCE(ia.freight_total_brl, 0)::numeric(12, 2) AS freight_total_brl,
    COALESCE(ia.order_items_total_brl, 0)::numeric(12, 2) AS order_items_total_brl,
    COALESCE(pa.payment_rows, 0) AS payment_rows,
    COALESCE(pa.payment_total_brl, 0)::numeric(12, 2) AS payment_total_brl,
    pa.max_installments,
    COALESCE(pp.primary_payment_type, 'unknown') AS primary_payment_type,
    lr.review_score,
    COALESCE(lr.has_comment, FALSE) AS has_review_comment,
    lr.review_creation_date
FROM staging.orders o
LEFT JOIN staging.customers c
    ON c.customer_id = o.customer_id
LEFT JOIN items_agg ia
    ON ia.order_id = o.order_id
LEFT JOIN payments_agg pa
    ON pa.order_id = o.order_id
LEFT JOIN primary_payment pp
    ON pp.order_id = o.order_id
LEFT JOIN latest_review lr
    ON lr.order_id = o.order_id;

CREATE INDEX idx_order_summary_order_id ON mart.order_summary (order_id);
CREATE INDEX idx_order_summary_buyer ON mart.order_summary (customer_unique_id);
CREATE INDEX idx_order_summary_month ON mart.order_summary (purchase_month);


-- ── 2. Seller performance mart (bridges E-Commerce <-> Marketing Funnel) ─────
DROP TABLE IF EXISTS mart.seller_performance CASCADE;

CREATE TABLE mart.seller_performance AS
WITH seller_order_items AS (
    SELECT
        seller_id,
        order_id,
        COUNT(*) AS items_in_order,
        SUM(price)::numeric(12, 2) AS order_gmv_brl,
        SUM(freight_value)::numeric(12, 2) AS order_freight_brl
    FROM staging.order_items
    GROUP BY seller_id, order_id
),
seller_order_grain AS (
    SELECT
        soi.seller_id,
        soi.order_id,
        soi.items_in_order,
        soi.order_gmv_brl,
        soi.order_freight_brl,
        o.order_status,
        o.is_delivered,
        o.order_purchase_timestamp,
        o.actual_delivery_days,
        o.is_late_delivery,
        r.review_score
    FROM seller_order_items soi
    JOIN staging.orders o
        ON o.order_id = soi.order_id
    LEFT JOIN staging.order_reviews r
        ON r.order_id = soi.order_id
       AND r.is_latest_order_review = TRUE
),
seller_agg AS (
    SELECT
        seller_id,
        COUNT(*) AS total_orders,
        COUNT(*) FILTER (WHERE is_delivered) AS delivered_orders,
        COALESCE(SUM(items_in_order) FILTER (WHERE is_delivered), 0) AS delivered_items_sold,
        COALESCE(SUM(order_gmv_brl) FILTER (WHERE is_delivered), 0)::numeric(12, 2) AS delivered_gmv_brl,
        COALESCE(SUM(order_freight_brl) FILTER (WHERE is_delivered), 0)::numeric(12, 2) AS delivered_freight_brl,
        COUNT(*) FILTER (WHERE is_delivered AND is_late_delivery IS NOT NULL) AS delivered_orders_with_sla,
        COUNT(*) FILTER (WHERE is_delivered AND is_late_delivery) AS delivered_late_orders,
        ROUND(AVG(actual_delivery_days) FILTER (WHERE is_delivered AND actual_delivery_days IS NOT NULL)::numeric, 2) AS avg_actual_delivery_days,
        COUNT(review_score) FILTER (WHERE is_delivered) AS reviewed_delivered_orders,
        COALESCE(SUM(review_score) FILTER (WHERE is_delivered), 0) AS sum_review_scores,
        ROUND(AVG(review_score) FILTER (WHERE is_delivered)::numeric, 2) AS avg_review_score,
        MIN(order_purchase_timestamp) FILTER (WHERE order_status NOT IN ('canceled', 'unavailable')) AS first_valid_order_ts,
        MAX(order_purchase_timestamp) FILTER (WHERE order_status NOT IN ('canceled', 'unavailable')) AS last_valid_order_ts
    FROM seller_order_grain
    GROUP BY seller_id
),
deals_dedup AS (
    SELECT DISTINCT ON (seller_id)
        seller_id,
        mql_id,
        won_date,
        business_segment,
        lead_type,
        lead_behaviour_profile,
        business_type,
        has_company,
        has_gtin,
        average_stock,
        declared_product_catalog_size,
        declared_monthly_revenue
    FROM staging.closed_deals
    WHERE seller_id IS NOT NULL
    ORDER BY seller_id, won_date DESC NULLS LAST, mql_id DESC
)
SELECT
    COALESCE(s.seller_id, cd.seller_id) AS seller_id,
    s.seller_city,
    s.seller_state,
    (cd.seller_id IS NOT NULL) AS is_funnel_acquired,
    cd.mql_id,
    m.origin,
    m.landing_page_id,
    m.first_contact_date,
    cd.won_date,
    cd.business_segment,
    cd.lead_type,
    cd.business_type,
    cd.lead_behaviour_profile,
    CASE
        WHEN cd.won_date IS NOT NULL AND m.first_contact_date IS NOT NULL
        THEN (cd.won_date::date - m.first_contact_date)
        ELSE NULL
    END AS days_to_close,
    CASE
        WHEN cd.won_date IS NOT NULL AND sa.first_valid_order_ts IS NOT NULL
        THEN (sa.first_valid_order_ts::date - cd.won_date::date)
        ELSE NULL
    END AS days_to_first_order,
    COALESCE(sa.total_orders, 0) AS total_orders,
    COALESCE(sa.delivered_orders, 0) AS delivered_orders,
    COALESCE(sa.delivered_items_sold, 0) AS delivered_items_sold,
    COALESCE(sa.delivered_gmv_brl, 0)::numeric(12, 2) AS delivered_gmv_brl,
    COALESCE(sa.delivered_freight_brl, 0)::numeric(12, 2) AS delivered_freight_brl,
    COALESCE(sa.delivered_orders_with_sla, 0) AS delivered_orders_with_sla,
    COALESCE(sa.delivered_late_orders, 0) AS delivered_late_orders,
    ROUND(
        (COALESCE(sa.delivered_late_orders, 0)::numeric
         / NULLIF(sa.delivered_orders_with_sla, 0)) * 100.0,
        2
    ) AS late_delivery_rate_pct,
    sa.avg_actual_delivery_days,
    COALESCE(sa.reviewed_delivered_orders, 0) AS reviewed_delivered_orders,
    COALESCE(sa.sum_review_scores, 0) AS sum_review_scores,
    sa.avg_review_score,
    sa.first_valid_order_ts,
    sa.last_valid_order_ts
FROM staging.sellers s
FULL OUTER JOIN deals_dedup cd
    ON cd.seller_id = s.seller_id
LEFT JOIN seller_agg sa
    ON sa.seller_id = COALESCE(s.seller_id, cd.seller_id)
LEFT JOIN staging.mql m
    ON m.mql_id = cd.mql_id;

CREATE INDEX idx_seller_perf_seller_id ON mart.seller_performance (seller_id);
CREATE INDEX idx_seller_perf_origin ON mart.seller_performance (origin);


-- ── 3. Buyer-level RFM segmentation (uses customer_unique_id) ────────────────
DROP TABLE IF EXISTS mart.customer_rfm CASCADE;

CREATE TABLE mart.customer_rfm AS
WITH ref_date AS (
    SELECT (MAX(order_purchase_timestamp)::date + 1) AS snapshot_date
    FROM mart.order_summary
    WHERE is_delivered
),
buyer_agg AS (
    SELECT
        o.customer_unique_id,
        MODE() WITHIN GROUP (ORDER BY o.customer_state) AS primary_state,
        MIN(o.order_purchase_timestamp)::date AS first_order_date,
        MAX(o.order_purchase_timestamp)::date AS last_order_date,
        (SELECT snapshot_date FROM ref_date) - MAX(o.order_purchase_timestamp)::date AS recency_days,
        COUNT(DISTINCT o.order_id) AS frequency,
        ROUND(SUM(o.gmv_price_brl)::numeric, 2) AS monetary_gmv_brl,
        ROUND(SUM(o.order_items_total_brl)::numeric, 2) AS monetary_total_brl,
        ROUND(AVG(o.review_score)::numeric, 2) AS avg_review_score,
        COUNT(*) FILTER (WHERE o.is_late_delivery) AS late_orders
    FROM mart.order_summary o
    WHERE o.is_delivered
      AND o.customer_unique_id IS NOT NULL
    GROUP BY o.customer_unique_id
),
scored AS (
    SELECT
        *,
        -- Recency: 5 = most recent, 1 = oldest
        NTILE(5) OVER (ORDER BY recency_days DESC, customer_unique_id) AS r_score,
        -- Frequency: explicit buckets avoid arbitrary NTILE(5) ties across 1-order buyers
        CASE
            WHEN frequency >= 3 THEN 5
            WHEN frequency = 2 THEN 3
            ELSE 1
        END AS f_score,
        -- Monetary: 5 = highest spend, 1 = lowest spend
        NTILE(5) OVER (ORDER BY monetary_total_brl ASC, customer_unique_id) AS m_score
    FROM buyer_agg
)
SELECT
    customer_unique_id,
    primary_state,
    first_order_date,
    last_order_date,
    recency_days,
    frequency,
    monetary_gmv_brl,
    monetary_total_brl,
    avg_review_score,
    late_orders,
    r_score,
    f_score,
    m_score,
    (r_score::text || f_score::text || m_score::text) AS rfm_code,
    CASE
        WHEN frequency >= 3 OR (frequency = 2 AND m_score >= 4) THEN 'VIP Repeat Buyers'
        WHEN frequency = 2 THEN 'Loyal Repeaters'
        WHEN r_score >= 4 AND m_score >= 4 THEN 'Recent High-Value (One-Time)'
        WHEN r_score >= 4 THEN 'Recent Standard (One-Time)'
        WHEN r_score <= 2 AND m_score >= 4 THEN 'At-Risk High-Value (One-Time)'
        WHEN r_score = 3 THEN 'Needs Attention (One-Time)'
        ELSE 'Hibernating / Low-Value'
    END AS rfm_segment
FROM scored;

CREATE INDEX idx_customer_rfm_segment ON mart.customer_rfm (rfm_segment);


-- ── 4. Monthly cohort retention mart (delivered orders) ──────────────────────
DROP TABLE IF EXISTS mart.cohort_retention CASCADE;

CREATE TABLE mart.cohort_retention AS
WITH buyer_cohorts AS (
    SELECT
        customer_unique_id,
        MIN(purchase_month) AS cohort_month
    FROM mart.order_summary
    WHERE is_delivered
      AND customer_unique_id IS NOT NULL
    GROUP BY customer_unique_id
),
activity AS (
    SELECT
        bc.cohort_month,
        (
            (EXTRACT(YEAR FROM o.purchase_month) - EXTRACT(YEAR FROM bc.cohort_month)) * 12
            + (EXTRACT(MONTH FROM o.purchase_month) - EXTRACT(MONTH FROM bc.cohort_month))
        )::integer AS month_number,
        COUNT(DISTINCT o.customer_unique_id) AS active_buyers,
        ROUND(SUM(o.order_items_total_brl)::numeric, 2) AS cohort_revenue_brl
    FROM mart.order_summary o
    JOIN buyer_cohorts bc
        ON bc.customer_unique_id = o.customer_unique_id
    WHERE o.is_delivered
    GROUP BY bc.cohort_month, month_number
),
cohort_sizes AS (
    SELECT
        cohort_month,
        active_buyers AS cohort_size
    FROM activity
    WHERE month_number = 0
)
SELECT
    a.cohort_month,
    a.month_number,
    cs.cohort_size,
    a.active_buyers,
    ROUND((a.active_buyers::numeric / NULLIF(cs.cohort_size, 0)) * 100.0, 2) AS retention_rate_pct,
    a.cohort_revenue_brl
FROM activity a
JOIN cohort_sizes cs
    ON cs.cohort_month = a.cohort_month
ORDER BY a.cohort_month, a.month_number;


-- ── 5. Marketing Funnel -> Seller GMV & SLA channel performance mart ─────────
DROP TABLE IF EXISTS mart.funnel_channel_performance CASCADE;

CREATE TABLE mart.funnel_channel_performance AS
WITH deals_by_mql AS (
    SELECT DISTINCT ON (mql_id)
        mql_id,
        seller_id,
        won_date
    FROM staging.closed_deals
    WHERE mql_id IS NOT NULL
    ORDER BY mql_id, won_date DESC NULLS LAST, seller_id DESC
)
SELECT
    m.origin,
    COUNT(*) AS total_mqls,
    COUNT(cd.mql_id) AS closed_deals,
    ROUND((COUNT(cd.mql_id)::numeric / NULLIF(COUNT(*), 0)) * 100.0, 2) AS mql_to_deal_pct,
    COUNT(DISTINCT CASE WHEN sp.delivered_orders > 0 THEN cd.seller_id END) AS activated_sellers,
    ROUND(
        (COUNT(DISTINCT CASE WHEN sp.delivered_orders > 0 THEN cd.seller_id END)::numeric
         / NULLIF(COUNT(cd.mql_id), 0)) * 100.0,
        2
    ) AS deal_to_active_pct,
    ROUND(AVG(cd.won_date::date - m.first_contact_date)::numeric, 1) AS avg_days_to_close,
    -- Exclude rare negative intervals if an existing seller re-entered the funnel
    ROUND(AVG(sp.days_to_first_order) FILTER (WHERE sp.days_to_first_order >= 0)::numeric, 1) AS avg_days_to_first_order,
    SUM(COALESCE(sp.delivered_orders, 0))::integer AS delivered_orders,
    ROUND(SUM(COALESCE(sp.delivered_gmv_brl, 0))::numeric, 2) AS delivered_gmv_brl,
    ROUND(
        (SUM(COALESCE(sp.delivered_gmv_brl, 0)) / NULLIF(COUNT(cd.mql_id), 0))::numeric,
        2
    ) AS avg_gmv_per_closed_deal,
    ROUND(
        (SUM(COALESCE(sp.delivered_gmv_brl, 0))
         / NULLIF(COUNT(DISTINCT CASE WHEN sp.delivered_orders > 0 THEN cd.seller_id END), 0))::numeric,
        2
    ) AS avg_gmv_per_active_seller,
    ROUND(
        (SUM(COALESCE(sp.delivered_late_orders, 0))::numeric
         / NULLIF(SUM(COALESCE(sp.delivered_orders_with_sla, 0)), 0)) * 100.0,
        2
    ) AS late_delivery_rate_pct,
    ROUND(
        (SUM(COALESCE(sp.sum_review_scores, 0))::numeric
         / NULLIF(SUM(COALESCE(sp.reviewed_delivered_orders, 0)), 0)),
        2
    ) AS avg_review_score_weighted
FROM staging.mql m
LEFT JOIN deals_by_mql cd
    ON cd.mql_id = m.mql_id
LEFT JOIN mart.seller_performance sp
    ON sp.seller_id = cd.seller_id
GROUP BY m.origin
ORDER BY total_mqls DESC;

ANALYZE mart.order_summary;
ANALYZE mart.seller_performance;
ANALYZE mart.customer_rfm;
ANALYZE mart.cohort_retention;
ANALYZE mart.funnel_channel_performance;

-- Verify built mart row counts
SELECT table_name, row_count
FROM (
    SELECT 1 AS ord, 'mart.order_summary' AS table_name, COUNT(*) AS row_count FROM mart.order_summary
    UNION ALL SELECT 2, 'mart.seller_performance', COUNT(*) FROM mart.seller_performance
    UNION ALL SELECT 3, 'mart.customer_rfm', COUNT(*) FROM mart.customer_rfm
    UNION ALL SELECT 4, 'mart.cohort_retention', COUNT(*) FROM mart.cohort_retention
    UNION ALL SELECT 5, 'mart.funnel_channel_performance', COUNT(*) FROM mart.funnel_channel_performance
) t
ORDER BY ord;
