# Answers Table: 12 Business Questions

| Q | Answer | Definition / reconciliation |
|---:|---|---|
| 1 | 316,981 | Delivered orders after cleaning across all 16 weeks. |
| 2 | Bengaluru: INR 32,123,771.74; Mumbai: INR 29,164,027.49; Gurugram: INR 17,017,372.66; Hyderabad: INR 16,815,852.52 | Net GMV by city since launch, ranked. |
| 3 | 16.89% | Share of since-launch delivered orders placed at 00:00–04:00 IST. |
| 4 | Night: INR 475.08; Day: INR 575.30 | Average delivered GMV. |
| 5 | Night: 80.31%; Day: 66.58% | Delivered within promised minutes. |
| 6 | Night: INR -24.36; Day: INR 94.88 | Contribution margin per delivered order since launch. |
| 7 | Hyderabad: INR -54.67 | Most negative night contribution margin per order. |
| 8 | 85.72% | Customers with ≥2 night orders since launch. |
| 9 | Night: 2.72%; Day: 1.81% | Refunded GMV / delivered GMV. |
| 10 | 3,702 | Exact duplicates plus remaining duplicate order_id rows removed. |
| 11 | 102,224 | Raw rows whose timestamps end in Z. |
| 12 | Free delivery: 0.7467; Control: 0.6501; Lift: 14.85% | Night orders per assigned user since launch. |

## Exact SQL With Every Answer

### Q1
**Answer:** 316,981
```sql
-- 1. Delivered orders after cleaning across all 16 weeks
SELECT COUNT(*) AS delivered_orders
FROM delivered_orders
```

### Q2
**Answer:** Bengaluru: INR 32,123,771.74; Mumbai: INR 29,164,027.49; Gurugram: INR 17,017,372.66; Hyderabad: INR 16,815,852.52
```sql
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
ORDER BY net_gmv DESC
```

### Q3
**Answer:** 16.89%
```sql
-- 3. Share of since-launch orders in Night
SELECT 100.0 * SUM(CASE WHEN hour_band = 'Night' THEN 1 ELSE 0 END) / COUNT(*) AS night_share_pct
FROM delivered_orders
WHERE since_launch = 1
```

### Q4
**Answer:** Night: INR 475.08; Day: INR 575.30
```sql
-- 4. GMV AOV for Night and Day since launch
SELECT hour_band, AVG(gmv) AS average_gmv
FROM delivered_orders
WHERE since_launch = 1
GROUP BY hour_band
ORDER BY hour_band
```

### Q5
**Answer:** Night: 80.31%; Day: 66.58%
```sql
-- 5. On-time percentage for Night and Day since launch
SELECT hour_band,
       100.0 * SUM(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) / COUNT(*) AS on_time_pct
FROM delivered_orders
WHERE since_launch = 1
GROUP BY hour_band
ORDER BY hour_band
```

### Q6
**Answer:** Night: INR -24.36; Day: INR 94.88
```sql
-- 6. Contribution margin per order for Night and Day since launch
SELECT hour_band, AVG(contribution_margin) AS contribution_margin_per_order
FROM delivered_orders
WHERE since_launch = 1
GROUP BY hour_band
ORDER BY hour_band
```

### Q7
**Answer:** Hyderabad: INR -54.67
```sql
-- 7. City with the most negative night contribution margin per order
SELECT city, AVG(contribution_margin) AS night_contribution_margin_per_order
FROM delivered_orders
WHERE since_launch = 1 AND hour_band = 'Night'
GROUP BY city
ORDER BY night_contribution_margin_per_order ASC
LIMIT 1
```

### Q8
**Answer:** 85.72%
```sql
-- 8. Night repeat rate since launch
WITH night_customers AS (
  SELECT customer_id, COUNT(*) AS night_orders
  FROM delivered_orders
  WHERE since_launch = 1 AND hour_band = 'Night'
  GROUP BY customer_id
)
SELECT 100.0 * SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) / COUNT(*) AS repeat_rate_pct
FROM night_customers
```

### Q9
**Answer:** Night: 2.72%; Day: 1.81%
```sql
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
ORDER BY g.hour_band
```

### Q10
**Answer:** 3,702
```sql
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
  AS duplicate_order_rows_removed
```

### Q11
**Answer:** 102,224
```sql
-- 11. Raw rows with UTC/Z timestamp
SELECT COUNT(*) AS utc_stamped_raw_rows
FROM raw_orders
WHERE created_at LIKE '%Z'
```

### Q12
**Answer:** Free delivery: 0.7467; Control: 0.6501; Lift: 14.85%
```sql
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
ORDER BY a.experiment_group
```

## Data / Edge-Case Flags

- Raw rows: 340,249
- Exact duplicate rows removed: 1,133
- Near duplicate order_id rows removed: 2,569
- Duplicate order_id groups with status conflicts: 0
- City labels normalized: 13 raw variants to 4 canonical variants.
- Noncanonical city rows: 102,359 before normalization; 0 after.
- Test rows: 917 raw; 900 after deduplication; 900 removed.
- UTC/Z raw timestamps: 102,224 raw; 100,886 in the timestamp-converted cleaned set.
- UTC->IST timestamp conversion: 100,886 retained UTC rows converted; 0 failures.
- Refund rows: 10,128 raw; 10,086 after exact dedup; 10,005 after order dedup; 10,005 retained.
- Refund rows linked to original delivered order IDs: 10,005
- Unlinked refund rows: 0
- Refund event/order hour-band differences: 4,303 (refunds attributed to the original order's band).
- Night-enabled store-nights with zero orders: 0
- Fixed night-store cost allocated: INR 2,060,800.00 of INR 2,060,800.00.
- Delivered customers missing experiment assignment: 0
- Net GMV subtracts refund GMV abs by city; refund rows are not counted as delivered orders.
- Night store cost is 2,300 INR for each night-enabled store-night since 28 September; store-night cost is spread over that store-night's night orders.