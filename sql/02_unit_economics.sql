WITH since_launch AS (
  SELECT *
  FROM delivered_orders
  WHERE since_launch = 1
)
SELECT
  SUM(gmv) AS gmv,
  SUM(discount) AS discounts,
  SUM(gmv - discount) AS gmv_net_of_discount,
  SUM(delivery_fee) AS delivery_fee,
  SUM(net_revenue) AS net_revenue,
  SUM(rider_cost) AS rider_cost,
  SUM(packaging_cost) AS packaging_cost,
  SUM(night_store_cost) AS night_store_cost,
  SUM(refund_impact_allocated) AS refund_margin_impact,
  SUM(contribution_margin) AS contribution_margin
FROM since_launch;

SELECT hour_band,
       COUNT(*) AS orders,
       AVG(gmv) AS gmv_per_order,
       AVG(discount) AS discount_per_order,
       AVG(delivery_fee) AS delivery_fee_per_order,
       AVG(net_revenue) AS net_revenue_per_order,
       AVG(rider_cost) AS rider_cost_per_order,
       AVG(packaging_cost) AS packaging_cost_per_order,
       AVG(night_store_cost) AS night_store_cost_per_order,
       AVG(refund_impact_allocated) AS refund_margin_impact_per_order,
       AVG(contribution_margin) AS contribution_margin_per_order
FROM delivered_orders
WHERE since_launch = 1
GROUP BY hour_band;

SELECT hour,
       COUNT(*) AS orders,
       AVG(contribution_margin) AS contribution_margin_per_order
FROM delivered_orders
WHERE since_launch = 1
GROUP BY hour
ORDER BY hour;

SELECT city,
       COUNT(*) AS orders,
       AVG(contribution_margin) AS contribution_margin_per_order
FROM delivered_orders
WHERE since_launch = 1
GROUP BY city
ORDER BY contribution_margin_per_order;
