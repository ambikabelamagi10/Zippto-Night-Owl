-- Q1 Delivered orders after cleaning
SELECT count(*) AS delivered_orders FROM orders;

-- Q2 Net GMV by city since launch
SELECT city, round(sum(gmv),2) AS gmv, round(sum(refund_amount),2) AS refunds,
       round(sum(gmv - refund_amount),2) AS net_gmv,
       rank() OVER (ORDER BY sum(gmv - refund_amount) DESC) AS rnk
FROM orders WHERE since_launch GROUP BY city ORDER BY rnk;

-- Q3 Night share of orders since launch
SELECT count(*) FILTER (is_night) AS night_orders, count(*) AS all_orders,
       round(100.0 * count(*) FILTER (is_night) / count(*), 2) AS night_share_pct
FROM orders WHERE since_launch;

-- Q4 Average order value
SELECT is_night, round(avg(gmv),2) AS aov FROM orders WHERE since_launch GROUP BY is_night ORDER BY is_night DESC;

-- Q5 On-time %
SELECT is_night, round(100.0 * avg(CASE WHEN on_time THEN 1 ELSE 0 END),2) AS on_time_pct
FROM orders WHERE since_launch GROUP BY is_night ORDER BY is_night DESC;

-- Q6 Contribution margin per order
WITH sc AS (SELECT sum(store_cost) AS total FROM store_nights)
SELECT is_night, count(*) AS orders, round(avg(net_revenue),2) AS net_revenue,
       round(avg(rider_cost),2) AS rider, round(avg(packaging_cost),2) AS packaging,
       round(CASE WHEN is_night THEN any_value(sc.total)/count(*) ELSE 0 END,2) AS night_store,
       round(avg(variable_margin) - CASE WHEN is_night THEN any_value(sc.total)/count(*) ELSE 0 END,2) AS margin_per_order
FROM orders, sc WHERE since_launch GROUP BY is_night ORDER BY is_night DESC;

-- Q7 Contribution margin per night order by city
WITH sc AS (SELECT city, sum(store_cost) AS total FROM store_nights GROUP BY city)
SELECT o.city, count(*) AS night_orders, round(avg(variable_margin),2) AS before_store_cost,
       round(any_value(sc.total)/count(*),2) AS store_cost,
       round(avg(variable_margin) - any_value(sc.total)/count(*),2) AS margin_per_order
FROM orders o JOIN sc USING (city) WHERE since_launch AND is_night
GROUP BY o.city ORDER BY margin_per_order;

-- Q8 Night repeat rate
WITH n AS (SELECT customer_id, count(*) AS k FROM orders WHERE since_launch AND is_night GROUP BY 1)
SELECT count(*) AS night_customers, count(*) FILTER (k >= 2) AS repeaters,
       round(100.0 * count(*) FILTER (k >= 2) / count(*),2) AS repeat_pct FROM n;

-- Q9 Refund rate (refund belongs to the original order's time)
SELECT is_night, round(sum(refund_amount),2) AS refunded, round(sum(gmv),2) AS gmv,
       round(100.0 * sum(refund_amount) / sum(gmv),2) AS refund_pct
FROM orders WHERE since_launch GROUP BY is_night ORDER BY is_night DESC;

-- Q10 Duplicate rows removed
SELECT count(*) - count(DISTINCT order_id) AS duplicate_rows,
       count(*) FILTER (status <> 'REFUNDED') - count(DISTINCT order_id) FILTER (status <> 'REFUNDED') AS in_order_rows,
       count(*) FILTER (status = 'REFUNDED') - count(DISTINCT order_id) FILTER (status = 'REFUNDED') AS in_refund_rows
FROM raw_orders;

-- Q11 Raw rows in UTC
SELECT count(*) AS utc_rows FROM raw_orders WHERE created_at LIKE '%Z';

-- Q12 Night orders per assigned user, by group
WITH g AS (
  SELECT e.experiment_group, count(DISTINCT e.customer_id) AS users, count(o.order_id) AS night_orders
  FROM experiment e LEFT JOIN orders o ON o.customer_id = e.customer_id AND o.is_night AND o.since_launch
  GROUP BY 1)
SELECT experiment_group, users, night_orders, round(night_orders/users,4) AS per_user,
       round(100.0*((night_orders/users) / (SELECT night_orders/users FROM g WHERE experiment_group='control') - 1),2) AS lift_pct
FROM g ORDER BY 1 DESC;
