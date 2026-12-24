# The 12 answers with their queries

### Q1 Delivered orders after cleaning

|   delivered_orders |
|-------------------:|
|             316981 |

```sql
SELECT count(*) AS delivered_orders FROM orders;
```

### Q2 Net GMV by city since launch

| city      |         gmv |   refunds |     net_gmv |   rnk |
|:----------|------------:|----------:|------------:|------:|
| Bengaluru | 3.27689e+07 |    645157 | 3.21238e+07 |     1 |
| Mumbai    | 2.97502e+07 |    586163 | 2.9164e+07  |     2 |
| Gurugram  | 1.73517e+07 |    334294 | 1.70174e+07 |     3 |
| Hyderabad | 1.7133e+07  |    317167 | 1.68159e+07 |     4 |

```sql
SELECT city, round(sum(gmv),2) AS gmv, round(sum(refund_amount),2) AS refunds,
       round(sum(gmv - refund_amount),2) AS net_gmv,
       rank() OVER (ORDER BY sum(gmv - refund_amount) DESC) AS rnk
FROM orders WHERE since_launch GROUP BY city ORDER BY rnk;
```

### Q3 Night share of orders since launch

|   night_orders |   all_orders |   night_share_pct |
|---------------:|-------------:|------------------:|
|          29343 |       173726 |             16.89 |

```sql
SELECT count(*) FILTER (is_night) AS night_orders, count(*) AS all_orders,
       round(100.0 * count(*) FILTER (is_night) / count(*), 2) AS night_share_pct
FROM orders WHERE since_launch;
```

### Q4 Average order value

| is_night   |    aov |
|:-----------|-------:|
| True       | 475.08 |
| False      | 575.3  |

```sql
SELECT is_night, round(avg(gmv),2) AS aov FROM orders WHERE since_launch GROUP BY is_night ORDER BY is_night DESC;
```

### Q5 On-time %

| is_night   |   on_time_pct |
|:-----------|--------------:|
| True       |         80.31 |
| False      |         66.58 |

```sql
SELECT is_night, round(100.0 * avg(CASE WHEN on_time THEN 1 ELSE 0 END),2) AS on_time_pct
FROM orders WHERE since_launch GROUP BY is_night ORDER BY is_night DESC;
```

### Q6 Contribution margin per order

| is_night   |   orders |   net_revenue |   rider |   packaging |   night_store |   margin_per_order |
|:-----------|---------:|--------------:|--------:|------------:|--------------:|-------------------:|
| True       |    29343 |        113.71 |   58    |           7 |         70.23 |             -21.52 |
| False      |   144383 |        138.99 |   34.81 |           7 |          0    |              97.17 |

```sql
WITH sc AS (SELECT sum(store_cost) AS total FROM store_nights)
SELECT is_night, count(*) AS orders, round(avg(net_revenue),2) AS net_revenue,
       round(avg(rider_cost),2) AS rider, round(avg(packaging_cost),2) AS packaging,
       round(CASE WHEN is_night THEN any_value(sc.total)/count(*) ELSE 0 END,2) AS night_store,
       round(avg(variable_margin) - CASE WHEN is_night THEN any_value(sc.total)/count(*) ELSE 0 END,2) AS margin_per_order
FROM orders, sc WHERE since_launch GROUP BY is_night ORDER BY is_night DESC;
```

### Q7 Contribution margin per night order by city

| city      |   night_orders |   before_store_cost |   store_cost |   margin_per_order |
|:----------|---------------:|--------------------:|-------------:|-------------------:|
| Hyderabad |           5061 |               49.65 |       101.8  |             -52.14 |
| Gurugram  |           5239 |               47.68 |        98.34 |             -50.65 |
| Mumbai    |           8973 |               48.01 |        57.42 |              -9.41 |
| Bengaluru |          10070 |               49.39 |        51.16 |              -1.77 |

```sql
WITH sc AS (SELECT city, sum(store_cost) AS total FROM store_nights GROUP BY city)
SELECT o.city, count(*) AS night_orders, round(avg(variable_margin),2) AS before_store_cost,
       round(any_value(sc.total)/count(*),2) AS store_cost,
       round(avg(variable_margin) - any_value(sc.total)/count(*),2) AS margin_per_order
FROM orders o JOIN sc USING (city) WHERE since_launch AND is_night
GROUP BY o.city ORDER BY margin_per_order;
```

### Q8 Night repeat rate

|   night_customers |   repeaters |   repeat_pct |
|------------------:|------------:|-------------:|
|              8968 |        7687 |        85.72 |

```sql
WITH n AS (SELECT customer_id, count(*) AS k FROM orders WHERE since_launch AND is_night GROUP BY 1)
SELECT count(*) AS night_customers, count(*) FILTER (k >= 2) AS repeaters,
       round(100.0 * count(*) FILTER (k >= 2) / count(*),2) AS repeat_pct FROM n;
```

### Q9 Refund rate (refund belongs to the original order's time)

| is_night   |         refunded |         gmv |   refund_pct |
|:-----------|-----------------:|------------:|-------------:|
| True       | 378998           | 1.39402e+07 |         2.72 |
| False      |      1.50378e+06 | 8.30637e+07 |         1.81 |

```sql
SELECT is_night, round(sum(refund_amount),2) AS refunded, round(sum(gmv),2) AS gmv,
       round(100.0 * sum(refund_amount) / sum(gmv),2) AS refund_pct
FROM orders WHERE since_launch GROUP BY is_night ORDER BY is_night DESC;
```

### Q10 Duplicate rows removed

|   duplicate_rows |   in_order_rows |   in_refund_rows |
|-----------------:|----------------:|-----------------:|
|             3702 |            3579 |              123 |

```sql
SELECT count(*) - count(DISTINCT order_id) AS duplicate_rows,
       count(*) FILTER (status <> 'REFUNDED') - count(DISTINCT order_id) FILTER (status <> 'REFUNDED') AS in_order_rows,
       count(*) FILTER (status = 'REFUNDED') - count(DISTINCT order_id) FILTER (status = 'REFUNDED') AS in_refund_rows
FROM raw_orders;
```

### Q11 Raw rows in UTC

|   utc_rows |
|-----------:|
|     102224 |

```sql
SELECT count(*) AS utc_rows FROM raw_orders WHERE created_at LIKE '%Z';
```

### Q12 Night orders per assigned user, by group

| experiment_group   |   users |   night_orders |   per_user |   lift_pct |
|:-------------------|--------:|---------------:|-----------:|-----------:|
| free_delivery      |   21098 |          15754 |     0.7467 |      14.85 |
| control            |   20902 |          13589 |     0.6501 |       0    |

```sql
WITH g AS (
  SELECT e.experiment_group, count(DISTINCT e.customer_id) AS users, count(o.order_id) AS night_orders
  FROM experiment e LEFT JOIN orders o ON o.customer_id = e.customer_id AND o.is_night AND o.since_launch
  GROUP BY 1)
SELECT experiment_group, users, night_orders, round(night_orders/users,4) AS per_user,
       round(100.0*((night_orders/users) / (SELECT night_orders/users FROM g WHERE experiment_group='control') - 1),2) AS lift_pct
FROM g ORDER BY 1 DESC;
```
