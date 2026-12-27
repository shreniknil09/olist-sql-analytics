-- Project 2: Olist E-Commerce + Marketing Funnel Analytics
-- Layer 2: Automated data quality, fan-out trap, and cross-dataset bridge audit

WITH audit AS (
    -- 1. Raw table row counts
    SELECT 10 AS ord, 'row_counts' AS check_area, 'raw.customers' AS check_name, COUNT(*)::text AS metric_value, 'INFO' AS status FROM raw.customers
    UNION ALL SELECT 11, 'row_counts', 'raw.geolocation', COUNT(*)::text, 'INFO' FROM raw.geolocation
    UNION ALL SELECT 12, 'row_counts', 'raw.orders', COUNT(*)::text, 'INFO' FROM raw.orders
    UNION ALL SELECT 13, 'row_counts', 'raw.order_items', COUNT(*)::text, 'INFO' FROM raw.order_items
    UNION ALL SELECT 14, 'row_counts', 'raw.order_payments', COUNT(*)::text, 'INFO' FROM raw.order_payments
    UNION ALL SELECT 15, 'row_counts', 'raw.order_reviews', COUNT(*)::text, 'INFO' FROM raw.order_reviews
    UNION ALL SELECT 16, 'row_counts', 'raw.products', COUNT(*)::text, 'INFO' FROM raw.products
    UNION ALL SELECT 17, 'row_counts', 'raw.sellers', COUNT(*)::text, 'INFO' FROM raw.sellers
    UNION ALL SELECT 18, 'row_counts', 'raw.category_translation', COUNT(*)::text, 'INFO' FROM raw.category_translation
    UNION ALL SELECT 19, 'row_counts', 'raw.mql', COUNT(*)::text, 'INFO' FROM raw.mql
    UNION ALL SELECT 20, 'row_counts', 'raw.closed_deals', COUNT(*)::text, 'INFO' FROM raw.closed_deals

    -- 2. Primary / business key integrity & buyer grain
    UNION ALL
    SELECT 30, 'keys_and_dups', 'orders: duplicate order_id rows',
           (COUNT(*) - COUNT(DISTINCT order_id))::text,
           CASE WHEN COUNT(*) = COUNT(DISTINCT order_id) THEN 'PASS' ELSE 'FAIL' END
    FROM raw.orders

    UNION ALL
    SELECT 31, 'keys_and_dups', 'customers: duplicate customer_id rows',
           (COUNT(*) - COUNT(DISTINCT customer_id))::text,
           CASE WHEN COUNT(*) = COUNT(DISTINCT customer_id) THEN 'PASS' ELSE 'FAIL' END
    FROM raw.customers

    UNION ALL
    SELECT 32, 'keys_and_dups', 'customers: unique buyers (customer_unique_id)',
           COUNT(DISTINCT customer_unique_id)::text, 'INFO'
    FROM raw.customers

    UNION ALL
    SELECT 33, 'keys_and_dups', 'order_items: duplicate (order_id, order_item_id)',
           (COUNT(*) - COUNT(DISTINCT (order_id, order_item_id)))::text,
           CASE WHEN COUNT(*) = COUNT(DISTINCT (order_id, order_item_id)) THEN 'PASS' ELSE 'FAIL' END
    FROM raw.order_items

    UNION ALL
    SELECT 34, 'keys_and_dups', 'order_reviews: duplicate review_id rows',
           (COUNT(*) - COUNT(DISTINCT review_id))::text,
           CASE WHEN COUNT(*) = COUNT(DISTINCT review_id) THEN 'PASS' ELSE 'WARN' END
    FROM raw.order_reviews

    UNION ALL
    SELECT 35, 'keys_and_dups', 'order_reviews: extra rows (>1 review per order)',
           (COUNT(*) - COUNT(DISTINCT order_id))::text,
           CASE WHEN COUNT(*) = COUNT(DISTINCT order_id) THEN 'PASS' ELSE 'WARN' END
    FROM raw.order_reviews

    UNION ALL
    SELECT 36, 'keys_and_dups', 'category_translation: duplicate pt category keys',
           (COUNT(*) - COUNT(DISTINCT LOWER(TRIM(product_category_name))))::text,
           CASE WHEN COUNT(*) = COUNT(DISTINCT LOWER(TRIM(product_category_name))) THEN 'PASS' ELSE 'FAIL' END
    FROM raw.category_translation

    UNION ALL
    SELECT 37, 'keys_and_dups', 'mql: duplicate mql_id rows',
           (COUNT(*) - COUNT(DISTINCT mql_id))::text,
           CASE WHEN COUNT(*) = COUNT(DISTINCT mql_id) THEN 'PASS' ELSE 'FAIL' END
    FROM raw.mql

    UNION ALL
    SELECT 38, 'keys_and_dups', 'closed_deals: duplicate seller_id rows',
           (COUNT(*) - COUNT(DISTINCT seller_id))::text,
           CASE WHEN COUNT(*) = COUNT(DISTINCT seller_id) THEN 'PASS' ELSE 'FAIL' END
    FROM raw.closed_deals

    -- 3. Join fan-out traps
    UNION ALL
    SELECT 40, 'fanout_traps', 'orders with >1 item row',
           COUNT(*)::text, 'INFO'
    FROM (SELECT order_id FROM raw.order_items GROUP BY order_id HAVING COUNT(*) > 1) t

    UNION ALL
    SELECT 41, 'fanout_traps', 'orders with >1 distinct seller',
           COUNT(*)::text, 'INFO'
    FROM (SELECT order_id FROM raw.order_items GROUP BY order_id HAVING COUNT(DISTINCT seller_id) > 1) t

    UNION ALL
    SELECT 42, 'fanout_traps', 'orders with >1 payment row',
           COUNT(*)::text, 'INFO'
    FROM (SELECT order_id FROM raw.order_payments GROUP BY order_id HAVING COUNT(*) > 1) t

    UNION ALL
    SELECT 43, 'fanout_traps', 'naive items x payments extra fan-out rows',
           ((SELECT COUNT(*) FROM raw.order_items oi JOIN raw.order_payments op USING (order_id))
            - (SELECT COUNT(*) FROM raw.order_items))::text,
           'WARN'

    -- 4. Value & timestamp anomalies
    UNION ALL
    SELECT 50, 'anomalies', 'delivered orders missing delivery timestamp',
           COUNT(*)::text,
           CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'WARN' END
    FROM staging.orders
    WHERE is_delivered AND order_delivered_customer_date IS NULL

    UNION ALL
    SELECT 51, 'anomalies', 'delivered orders delivered before purchase',
           COUNT(*)::text,
           CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END
    FROM staging.orders
    WHERE is_delivered AND order_delivered_customer_date < order_purchase_timestamp

    UNION ALL
    SELECT 52, 'anomalies', 'products missing English category translation',
           COUNT(*)::text,
           CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'WARN' END
    FROM raw.products p
    LEFT JOIN raw.category_translation ct
        ON LOWER(TRIM(p.product_category_name)) = LOWER(TRIM(ct.product_category_name))
    WHERE NULLIF(TRIM(p.product_category_name), '') IS NOT NULL
      AND ct.product_category_name_english IS NULL

    UNION ALL
    SELECT 53, 'anomalies', 'products with NULL/blank category',
           COUNT(*)::text, 'WARN'
    FROM raw.products
    WHERE NULLIF(TRIM(product_category_name), '') IS NULL

    UNION ALL
    SELECT 54, 'anomalies', 'order_items with price <= 0 or freight < 0',
           COUNT(*)::text,
           CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'WARN' END
    FROM raw.order_items
    WHERE price <= 0 OR freight_value < 0

    UNION ALL
    SELECT 55, 'anomalies', 'orders where |payments - items| > 1.00 BRL',
           COUNT(*)::text, 'INFO'
    FROM (
        SELECT
            oi.order_id,
            SUM(oi.item_total_value) AS items_total
        FROM staging.order_items oi
        GROUP BY oi.order_id
    ) i
    JOIN (
        SELECT
            op.order_id,
            SUM(op.payment_value) AS pay_total
        FROM staging.order_payments op
        GROUP BY op.order_id
    ) p USING (order_id)
    WHERE ABS(p.pay_total - i.items_total) > 1.00

    -- 5. E-Commerce <-> Marketing Funnel bridge & date overlap
    UNION ALL
    SELECT 60, 'funnel_bridge', 'orders purchase date range',
           MIN(order_purchase_timestamp)::date || ' to ' || MAX(order_purchase_timestamp)::date,
           'INFO'
    FROM raw.orders

    UNION ALL
    SELECT 61, 'funnel_bridge', 'mql first_contact_date range',
           MIN(first_contact_date)::text || ' to ' || MAX(first_contact_date)::text,
           'INFO'
    FROM raw.mql

    UNION ALL
    SELECT 62, 'funnel_bridge', 'closed_deals won_date range',
           MIN(won_date)::date || ' to ' || MAX(won_date)::date,
           'INFO'
    FROM raw.closed_deals

    UNION ALL
    SELECT 63, 'funnel_bridge', 'closed_deals matching mql (mql_id)',
           COUNT(*)::text, 'INFO'
    FROM raw.closed_deals cd
    JOIN raw.mql m USING (mql_id)

    UNION ALL
    SELECT 64, 'funnel_bridge', 'closed_deals sellers present in raw.sellers',
           COUNT(*)::text, 'INFO'
    FROM raw.closed_deals cd
    JOIN raw.sellers s USING (seller_id)

    UNION ALL
    SELECT 65, 'funnel_bridge', 'closed_deals sellers with >=1 order item',
           COUNT(DISTINCT cd.seller_id)::text, 'INFO'
    FROM raw.closed_deals cd
    JOIN raw.order_items oi USING (seller_id)

    UNION ALL
    SELECT 66, 'funnel_bridge', 'closed_deals sellers with >=1 delivered order',
           COUNT(DISTINCT cd.seller_id)::text, 'INFO'
    FROM raw.closed_deals cd
    JOIN raw.order_items oi USING (seller_id)
    JOIN staging.orders o USING (order_id)
    WHERE o.is_delivered
)
SELECT check_area, check_name, metric_value, status
FROM audit
ORDER BY ord;
