-- Project 2: Olist E-Commerce + Marketing Funnel Analytics
-- Layer 1: Staging views (standardized types, typo fixes, safe joins & flags)

CREATE OR REPLACE VIEW staging.customers AS
SELECT
    customer_id,
    customer_unique_id,
    LPAD(TRIM(customer_zip_code_prefix), 5, '0') AS customer_zip_code_prefix,
    INITCAP(TRIM(customer_city)) AS customer_city,
    UPPER(TRIM(customer_state)) AS customer_state
FROM raw.customers;

CREATE OR REPLACE VIEW staging.geolocation_zip AS
SELECT
    LPAD(TRIM(geolocation_zip_code_prefix), 5, '0') AS zip_code_prefix,
    COUNT(*) AS raw_coord_points,
    ROUND(
        PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY geolocation_lat)::numeric,
        6
    ) AS lat_median,
    ROUND(
        PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY geolocation_lng)::numeric,
        6
    ) AS lng_median,
    MODE() WITHIN GROUP (ORDER BY INITCAP(TRIM(geolocation_city))) AS city_mode,
    MODE() WITHIN GROUP (ORDER BY UPPER(TRIM(geolocation_state))) AS state_mode
FROM raw.geolocation
WHERE geolocation_zip_code_prefix IS NOT NULL
  AND geolocation_lat IS NOT NULL
  AND geolocation_lng IS NOT NULL
GROUP BY LPAD(TRIM(geolocation_zip_code_prefix), 5, '0');

CREATE OR REPLACE VIEW staging.orders AS
SELECT
    order_id,
    customer_id,
    LOWER(TRIM(order_status)) AS order_status,
    order_purchase_timestamp,
    order_approved_at,
    order_delivered_carrier_date,
    order_delivered_customer_date,
    order_estimated_delivery_date,
    DATE_TRUNC('month', order_purchase_timestamp)::date AS purchase_month,
    (LOWER(TRIM(order_status)) = 'delivered') AS is_delivered,
    ROUND(
        (EXTRACT(EPOCH FROM (order_delivered_customer_date - order_purchase_timestamp)) / 86400.0)::numeric,
        2
    ) AS actual_delivery_days,
    ROUND(
        (EXTRACT(EPOCH FROM (order_estimated_delivery_date - order_purchase_timestamp)) / 86400.0)::numeric,
        2
    ) AS estimated_delivery_days,
    -- Olist stores estimated dates at 00:00:00; compare DATEs to avoid flagging same-day deliveries as late
    CASE
        WHEN order_delivered_customer_date IS NOT NULL
         AND order_estimated_delivery_date IS NOT NULL
        THEN (order_delivered_customer_date::date - order_estimated_delivery_date::date)
        ELSE NULL
    END AS delay_days,
    CASE
        WHEN LOWER(TRIM(order_status)) = 'delivered'
         AND order_delivered_customer_date IS NOT NULL
         AND order_estimated_delivery_date IS NOT NULL
        THEN (order_delivered_customer_date::date > order_estimated_delivery_date::date)
        ELSE NULL
    END AS is_late_delivery
FROM raw.orders;

CREATE OR REPLACE VIEW staging.order_items AS
SELECT
    order_id,
    order_item_id,
    product_id,
    seller_id,
    shipping_limit_date,
    price,
    freight_value,
    (COALESCE(price, 0) + COALESCE(freight_value, 0))::numeric(10, 2) AS item_total_value,
    CASE
        WHEN (COALESCE(price, 0) + COALESCE(freight_value, 0)) > 0
        THEN ROUND(
            (COALESCE(freight_value, 0) / (COALESCE(price, 0) + COALESCE(freight_value, 0)) * 100.0)::numeric,
            2
        )
        ELSE NULL
    END AS freight_share_pct
FROM raw.order_items;

CREATE OR REPLACE VIEW staging.order_payments AS
SELECT
    order_id,
    payment_sequential,
    COALESCE(NULLIF(LOWER(TRIM(payment_type)), ''), 'unknown') AS payment_type,
    payment_installments,
    payment_value
FROM raw.order_payments;

CREATE OR REPLACE VIEW staging.order_reviews AS
WITH ranked AS (
    SELECT
        review_id,
        order_id,
        review_score,
        NULLIF(TRIM(review_comment_title), '') AS review_comment_title,
        NULLIF(TRIM(review_comment_message), '') AS review_comment_message,
        (NULLIF(TRIM(review_comment_message), '') IS NOT NULL) AS has_comment,
        review_creation_date,
        review_answer_timestamp,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY
                review_answer_timestamp DESC NULLS LAST,
                review_creation_date DESC NULLS LAST,
                review_id DESC
        ) AS order_review_rn
    FROM raw.order_reviews
)
SELECT
    review_id,
    order_id,
    review_score,
    review_comment_title,
    review_comment_message,
    has_comment,
    review_creation_date,
    review_answer_timestamp,
    (order_review_rn = 1) AS is_latest_order_review
FROM ranked;

CREATE OR REPLACE VIEW staging.products AS
SELECT
    p.product_id,
    NULLIF(LOWER(TRIM(p.product_category_name)), '') AS category_pt,
    COALESCE(
        NULLIF(LOWER(TRIM(ct.product_category_name_english)), ''),
        NULLIF(LOWER(TRIM(p.product_category_name)), ''),
        'unknown'
    ) AS category_en,
    -- Fix Olist raw column spelling typos ("lenght" -> "length")
    p.product_name_lenght::integer AS product_name_length,
    p.product_description_lenght::integer AS product_description_length,
    p.product_photos_qty::integer AS product_photos_qty,
    p.product_weight_g,
    p.product_length_cm,
    p.product_height_cm,
    p.product_width_cm,
    CASE
        WHEN p.product_length_cm IS NOT NULL
         AND p.product_height_cm IS NOT NULL
         AND p.product_width_cm IS NOT NULL
        THEN (p.product_length_cm * p.product_height_cm * p.product_width_cm)
        ELSE NULL
    END AS product_volume_cm3
FROM raw.products p
LEFT JOIN raw.category_translation ct
    ON LOWER(TRIM(p.product_category_name)) = LOWER(TRIM(ct.product_category_name));

CREATE OR REPLACE VIEW staging.sellers AS
SELECT
    seller_id,
    LPAD(TRIM(seller_zip_code_prefix), 5, '0') AS seller_zip_code_prefix,
    INITCAP(TRIM(seller_city)) AS seller_city,
    UPPER(TRIM(seller_state)) AS seller_state
FROM raw.sellers;

CREATE OR REPLACE VIEW staging.mql AS
SELECT
    mql_id,
    first_contact_date,
    DATE_TRUNC('month', first_contact_date)::date AS first_contact_month,
    NULLIF(TRIM(landing_page_id), '') AS landing_page_id,
    COALESCE(NULLIF(LOWER(TRIM(origin)), ''), 'unknown') AS origin
FROM raw.mql;

CREATE OR REPLACE VIEW staging.closed_deals AS
SELECT
    mql_id,
    seller_id,
    NULLIF(TRIM(sdr_id), '') AS sdr_id,
    NULLIF(TRIM(sr_id), '') AS sr_id,
    won_date,
    DATE_TRUNC('month', won_date)::date AS won_month,
    COALESCE(NULLIF(LOWER(TRIM(business_segment)), ''), 'unknown') AS business_segment,
    COALESCE(NULLIF(LOWER(TRIM(lead_type)), ''), 'unknown') AS lead_type,
    COALESCE(NULLIF(LOWER(TRIM(lead_behaviour_profile)), ''), 'unknown') AS lead_behaviour_profile,
    has_company,
    has_gtin,
    NULLIF(TRIM(average_stock), '') AS average_stock,
    COALESCE(NULLIF(LOWER(TRIM(business_type)), ''), 'unknown') AS business_type,
    declared_product_catalog_size,
    declared_monthly_revenue
FROM raw.closed_deals;
