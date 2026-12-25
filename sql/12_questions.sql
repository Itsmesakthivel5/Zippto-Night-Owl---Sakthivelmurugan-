-- 1. Delivered orders after cleaning across all 16 weeks
SELECT COUNT(*) AS delivered_orders
FROM delivered_orders;

-- 2. Net GMV by city since launch, ranked
WITH delivered_gmv AS (
  SELECT city, SUM(gmv) AS delivered_gmv
  FROM delivered_orders
  WHERE since_launch = 1
  GROUP BY city
),
refund_gmv AS (
  SELECT order_city AS city, SUM(refund_gmv) AS refunded_gmv
  FROM refund_orders
  WHERE order_since_launch = 1
  GROUP BY order_city
)
SELECT d.city,
       d.delivered_gmv - COALESCE(r.refunded_gmv, 0) AS net_gmv
FROM delivered_gmv d LEFT JOIN refund_gmv r ON r.city = d.city
ORDER BY net_gmv DESC;

-- 3. Share of since-launch orders in Night
SELECT 100.0 * SUM(CASE WHEN hour_band = 'Night' THEN 1 ELSE 0 END) / COUNT(*) AS night_share_pct
FROM delivered_orders
WHERE since_launch = 1;

-- 4. GMV AOV for Night and Day since launch
SELECT hour_band, AVG(gmv) AS average_gmv
FROM delivered_orders
WHERE since_launch = 1
GROUP BY hour_band
ORDER BY hour_band;

-- 5. On-time percentage for Night and Day since launch
SELECT hour_band,
       100.0 * SUM(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) / COUNT(*) AS on_time_pct
FROM delivered_orders
WHERE since_launch = 1
GROUP BY hour_band
ORDER BY hour_band;

-- 6. Contribution margin per order for Night and Day since launch
SELECT hour_band, AVG(contribution_margin) AS contribution_margin_per_order
FROM delivered_orders
WHERE since_launch = 1
GROUP BY hour_band
ORDER BY hour_band;

-- 7. City with the most negative night contribution margin per order
SELECT city, AVG(contribution_margin) AS night_contribution_margin_per_order
FROM delivered_orders
WHERE since_launch = 1 AND hour_band = 'Night'
GROUP BY city
ORDER BY night_contribution_margin_per_order ASC
LIMIT 1;

-- 8. Night repeat rate since launch
WITH night_customers AS (
  SELECT customer_id, COUNT(*) AS night_orders
  FROM delivered_orders
  WHERE since_launch = 1 AND hour_band = 'Night'
  GROUP BY customer_id
)
SELECT 100.0 * SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) / COUNT(*) AS repeat_rate_pct
FROM night_customers;

-- 9. Refund rate: refunded GMV / delivered GMV, Night and Day since launch
WITH gmv AS (
  SELECT hour_band, SUM(gmv) AS gmv
  FROM delivered_orders
  WHERE since_launch = 1
  GROUP BY hour_band
),
refund AS (
  SELECT order_hour_band AS hour_band, SUM(refund_gmv) AS refunded_gmv
  FROM refund_orders
  WHERE order_since_launch = 1
  GROUP BY order_hour_band
)
SELECT g.hour_band,
       100.0 * COALESCE(r.refunded_gmv, 0) / g.gmv AS refund_rate_pct
FROM gmv g LEFT JOIN refund r ON r.hour_band = g.hour_band
ORDER BY g.hour_band;

-- 10. Duplicate order rows removed: exact plus remaining order_id duplicates
WITH exact_ranked AS (
  SELECT *,
         ROW_NUMBER() OVER (
           PARTITION BY order_id, customer_id, store_id, rider_id, city, created_at,
                        source_system, status, gmv, discount, delivery_fee, promo_code,
                        promised_minutes, delivered_minutes, is_test
           ORDER BY (SELECT NULL)
         ) AS exact_rn
  FROM raw_orders
),
exact_dedup AS (
  SELECT * FROM exact_ranked WHERE exact_rn = 1
),
near_ranked AS (
  SELECT *, ROW_NUMBER() OVER (
    PARTITION BY order_id ORDER BY (SELECT NULL)
  ) AS order_rn
  FROM exact_dedup
)
SELECT
  (SELECT COUNT(*) FROM raw_orders) - (SELECT COUNT(*) FROM exact_dedup)
  + (SELECT COUNT(*) FROM exact_dedup) - (SELECT COUNT(*) FROM near_ranked WHERE order_rn = 1)
  AS duplicate_order_rows_removed;

-- 11. Raw rows with UTC/Z timestamp
SELECT COUNT(*) AS utc_stamped_raw_rows
FROM raw_orders
WHERE created_at LIKE '%Z';

-- 12. Night orders per assigned user and lift
WITH assigned AS (
  SELECT customer_id, experiment_group
  FROM experiment_assignment
),
night AS (
  SELECT customer_id, COUNT(*) AS night_orders
  FROM delivered_orders
  WHERE since_launch = 1 AND hour_band = 'Night'
  GROUP BY customer_id
)
SELECT a.experiment_group,
       COUNT(*) AS assigned_users,
       SUM(COALESCE(n.night_orders, 0)) AS night_orders,
       1.0 * SUM(COALESCE(n.night_orders, 0)) / COUNT(*) AS night_orders_per_assigned_user
FROM assigned a LEFT JOIN night n ON n.customer_id = a.customer_id
GROUP BY a.experiment_group
ORDER BY a.experiment_group;
