-- Zippto Night Owl: cleaning. Dialect: DuckDB. {raw} is replaced with the raw data folder.
CREATE OR REPLACE TABLE raw_orders AS
SELECT * FROM read_csv('{raw}/orders.csv', header=true, all_varchar=true);
CREATE OR REPLACE TABLE customers  AS SELECT * FROM read_csv('{raw}/customers.csv', header=true);
CREATE OR REPLACE TABLE stores     AS SELECT * FROM read_csv('{raw}/stores.csv', header=true);
CREATE OR REPLACE TABLE experiment AS SELECT * FROM read_csv('{raw}/experiment_assignment.csv', header=true);
CREATE OR REPLACE TABLE rider_cost AS SELECT * FROM read_csv('{raw}/cost_rider_by_hour.csv', header=true);
CREATE OR REPLACE TABLE cost_sheet AS SELECT * FROM read_json_auto('{raw}/cost_sheet.json');

-- Step 1: correct types, put every time in IST, one spelling per city.
-- legacy_pos rows look like 2026-08-24T13:17:47Z (UTC), app rows like 2026-08-24 18:47:47 (IST).
CREATE OR REPLACE TABLE std_orders AS
SELECT
  order_id,
  replace(order_id, '-R', '') AS base_order_id,          -- refund O123-R belongs to order O123
  customer_id, store_id, rider_id,
  CASE lower(trim(city))
    WHEN 'blr' THEN 'Bengaluru' WHEN 'bangalore' THEN 'Bengaluru' WHEN 'bengaluru' THEN 'Bengaluru'
    WHEN 'bombay' THEN 'Mumbai' WHEN 'mumbai' THEN 'Mumbai'
    WHEN 'gurgaon' THEN 'Gurugram' WHEN 'gurugram' THEN 'Gurugram'
    WHEN 'hyd' THEN 'Hyderabad' WHEN 'hyderabad' THEN 'Hyderabad'
  END AS city,
  CAST(replace(replace(created_at, 'T', ' '), 'Z', '') AS TIMESTAMP)
    + CASE WHEN created_at LIKE '%Z' THEN INTERVAL 330 MINUTE ELSE INTERVAL 0 MINUTE END AS created_ist,
  source_system, status,
  CAST(gmv AS DOUBLE) AS gmv, CAST(discount AS DOUBLE) AS discount,
  CAST(delivery_fee AS DOUBLE) AS delivery_fee, promo_code,
  CAST(promised_minutes AS INT) AS promised_minutes,
  CAST(delivered_minutes AS DOUBLE) AS delivered_minutes,
  CAST(is_test AS BOOLEAN) AS is_test
FROM raw_orders;

-- Step 2: one row per order_id. All copies are identical once time and city are fixed, so any copy is fine.
CREATE OR REPLACE TABLE dedup_orders AS
SELECT * FROM std_orders
QUALIFY row_number() OVER (PARTITION BY order_id ORDER BY source_system) = 1;

-- Step 3: refunds in their own table (positive amount), keyed to the original order.
CREATE OR REPLACE TABLE refunds AS
SELECT base_order_id AS order_id, -gmv AS refund_amount, created_ist AS refunded_ist
FROM dedup_orders WHERE status = 'REFUNDED' AND NOT is_test;

-- Step 4: final table = real, delivered orders, with flags and variable margin.
CREATE OR REPLACE TABLE orders AS
SELECT
  o.order_id, o.customer_id, o.store_id, o.rider_id, o.city, o.created_ist,
  CAST(o.created_ist AS DATE) AS order_date,
  CAST(hour(o.created_ist) AS INT) AS hour,
  CASE WHEN hour(o.created_ist) < 4  THEN '00-04 Night'
       WHEN hour(o.created_ist) < 12 THEN '06-12 Morning'
       WHEN hour(o.created_ist) < 17 THEN '12-17 Afternoon'
       WHEN hour(o.created_ist) < 22 THEN '17-22 Evening'
       ELSE '22-24 Late evening' END AS hour_band,
  hour(o.created_ist) < 4 AS is_night,
  o.created_ist >= TIMESTAMP '2026-09-28 00:00:00' AS since_launch,
  CAST(date_diff('day', DATE '2026-08-03', CAST(o.created_ist AS DATE)) // 7 + 1 AS INT) AS week_no,
  e.experiment_group,
  o.promo_code, o.gmv, o.discount, o.delivery_fee,
  o.promised_minutes, o.delivered_minutes,
  o.delivered_minutes <= o.promised_minutes AS on_time,
  coalesce(r.refund_amount, 0) AS refund_amount,
  c.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee AS net_revenue,
  rc.rider_cost_per_order AS rider_cost,
  c.packaging_cost_per_order AS packaging_cost,
  c.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee
    - rc.rider_cost_per_order - c.packaging_cost_per_order AS variable_margin
FROM dedup_orders o
CROSS JOIN cost_sheet c
JOIN rider_cost rc ON rc.hour = hour(o.created_ist)
JOIN experiment e USING (customer_id)
LEFT JOIN refunds r ON r.order_id = o.order_id
WHERE o.status = 'DELIVERED' AND NOT o.is_test;

-- Step 5: every night-enabled store x every night since launch, including nights with zero orders.
CREATE OR REPLACE TABLE store_nights AS
SELECT s.store_id, s.city, CAST(d.night AS DATE) AS night,
       c.night_store_cost_per_store_per_night_inr AS store_cost,
       count(o.order_id) AS orders
FROM (SELECT * FROM stores WHERE night_enabled) s
CROSS JOIN (SELECT unnest(generate_series(DATE '2026-09-28',
             (SELECT max(order_date) FROM orders), INTERVAL 1 DAY)) AS night) d
CROSS JOIN cost_sheet c
LEFT JOIN orders o ON o.store_id = s.store_id AND o.is_night AND o.order_date = CAST(d.night AS DATE)
GROUP BY ALL;

-- Step 6: give each night order its share of that store-night's Rs 2,300 (cost sheet rule).
-- A CHECK in run_pipeline.py proves the shares add back to the full store bill.
CREATE OR REPLACE TABLE orders AS
SELECT o.*, coalesce(sn.store_cost / sn.orders, 0) AS store_cost_share,
       o.variable_margin - coalesce(sn.store_cost / sn.orders, 0) AS margin
FROM orders o
LEFT JOIN store_nights sn ON o.is_night AND sn.store_id = o.store_id AND sn.night = o.order_date AND sn.orders > 0;
