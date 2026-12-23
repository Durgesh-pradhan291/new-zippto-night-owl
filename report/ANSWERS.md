# Answer table

| Question | Answer |
|---|---|
| Q1. Delivered orders after cleaning (all 16 weeks) | delivered_orders = 316981 |
| Q2. Net GMV by city since launch, ranked | city = Bengaluru, net_gmv = 32123771.74; city = Mumbai, net_gmv = 29164027.49; city = Gurugram, net_gmv = 17017372.66; city = Hyderabad, net_gmv = 16815852.52 |
| Q3. Night share of orders since launch (%) | night_share_pct = 16.89 |
| Q4. AOV (GMV), night vs day, since launch | period = night, aov = 475.08; period = day, aov = 575.3 |
| Q5. On-time %, night vs day, since launch | period = night, on_time_pct = 80.31; period = day, on_time_pct = 66.58 |
| Q6. Contribution margin per order, night vs day, since launch | period = night, orders = 29343, cm_per_order = -21.52; period = day, orders = 144383, cm_per_order = 97.17 |
| Q7. City with most negative CM per night order | city = Hyderabad, cm_per_night_order = -52.14; city = Gurugram, cm_per_night_order = -50.65; city = Mumbai, cm_per_night_order = -9.41; city = Bengaluru, cm_per_night_order = -1.77 |
| Q8. Night repeat rate (%) | repeat_rate_pct = 85.72, night_customers = 8968 |
| Q9. Refund rate (% of GMV), night vs day, since launch | period = night, refund_rate_pct = 2.719; period = day, refund_rate_pct = 1.81 |
| Q10. Duplicate order rows removed | duplicate_rows_removed = 3702 |
| Q11. Raw rows stamped in UTC | utc_raw_rows = 102224 |
| Q12. Experiment: night orders per assigned user and lift | free_delivery = 0.7467, control = 0.6501, lift_pct = 14.85 |

## Q1. Delivered orders after cleaning (all 16 weeks)

|   delivered_orders |
|-------------------:|
|             316981 |

```sql
SELECT count(*) AS delivered_orders FROM orders_clean;
```

## Q2. Net GMV by city since launch, ranked

| city      |     net_gmv |
|:----------|------------:|
| Bengaluru | 32123771.74 |
| Mumbai    | 29164027.49 |
| Gurugram  | 17017372.66 |
| Hyderabad | 16815852.52 |

```sql
SELECT city, round(sum(gmv-refund),2) AS net_gmv FROM orders_clean WHERE post_launch GROUP BY 1 ORDER BY 2 DESC;
```

## Q3. Night share of orders since launch (%)

|   night_share_pct |
|------------------:|
|             16.89 |

```sql
SELECT round(100.0*avg(is_night::INT),2) AS night_share_pct FROM orders_clean WHERE post_launch;
```

## Q4. AOV (GMV), night vs day, since launch

| period   |    aov |
|:---------|-------:|
| night    | 475.08 |
| day      | 575.3  |

```sql
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period, round(avg(gmv),2) AS aov FROM orders_clean WHERE post_launch GROUP BY 1 ORDER BY 1 DESC;
```

## Q5. On-time %, night vs day, since launch

| period   |   on_time_pct |
|:---------|--------------:|
| night    |         80.31 |
| day      |         66.58 |

```sql
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period, round(100.0*avg((delivered_minutes<=promised_minutes)::INT),2) AS on_time_pct FROM orders_clean WHERE post_launch GROUP BY 1 ORDER BY 1 DESC;
```

## Q6. Contribution margin per order, night vs day, since launch

| period   |   orders |   cm_per_order |
|:---------|---------:|---------------:|
| night    |    29343 |         -21.52 |
| day      |   144383 |          97.17 |

```sql
WITH v AS (SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period, count(*) orders, sum(net_revenue-rider_cost-packaging_cost) var_cm FROM orders_clean WHERE post_launch GROUP BY 1)
SELECT period, orders, round((var_cm - CASE WHEN period='night' THEN (SELECT sum(store_cost) FROM store_nights) ELSE 0 END)/orders,2) AS cm_per_order FROM v ORDER BY period DESC;
```

## Q7. City with most negative CM per night order

| city      |   cm_per_night_order |
|:----------|---------------------:|
| Hyderabad |               -52.14 |
| Gurugram  |               -50.65 |
| Mumbai    |                -9.41 |
| Bengaluru |                -1.77 |

```sql
WITH v AS (SELECT city, count(*) orders, sum(net_revenue-rider_cost-packaging_cost) var_cm FROM orders_clean WHERE post_launch AND is_night GROUP BY 1),
s AS (SELECT city, sum(store_cost) store_cost FROM store_nights GROUP BY 1)
SELECT city, round((var_cm-store_cost)/orders,2) AS cm_per_night_order FROM v JOIN s USING(city) ORDER BY 2;
```

## Q8. Night repeat rate (%)

|   repeat_rate_pct |   night_customers |
|------------------:|------------------:|
|             85.72 |              8968 |

```sql
SELECT round(100.0*avg((k>=2)::INT),2) AS repeat_rate_pct, count(*) AS night_customers
FROM (SELECT customer_id, count(*) k FROM orders_clean WHERE post_launch AND is_night GROUP BY 1);
```

## Q9. Refund rate (% of GMV), night vs day, since launch

| period   |   refund_rate_pct |
|:---------|------------------:|
| night    |             2.719 |
| day      |             1.81  |

```sql
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period, round(100.0*sum(refund)/sum(gmv),3) AS refund_rate_pct FROM orders_clean WHERE post_launch GROUP BY 1 ORDER BY 1 DESC;
```

## Q10. Duplicate order rows removed

|   duplicate_rows_removed |
|-------------------------:|
|                     3702 |

```sql
SELECT (SELECT count(*) FROM std)-(SELECT count(*) FROM dedup) AS duplicate_rows_removed;
```

## Q11. Raw rows stamped in UTC

|   utc_raw_rows |
|---------------:|
|         102224 |

```sql
SELECT count(*) AS utc_raw_rows FROM raw_orders WHERE created_at LIKE '%Z';
```

## Q12. Experiment: night orders per assigned user and lift

|   free_delivery |   control |   lift_pct |
|----------------:|----------:|-----------:|
|          0.7467 |    0.6501 |      14.85 |

```sql
WITH a AS (SELECT experiment_group g, count(*) users FROM experiment GROUP BY 1),
o AS (SELECT experiment_group g, count(*) orders FROM orders_clean WHERE post_launch AND is_night GROUP BY 1),
r AS (SELECT g, users, orders, orders*1.0/users AS per_user FROM a JOIN o USING(g))
SELECT round(f.per_user,4) AS free_delivery, round(c.per_user,4) AS control, round(100*(f.per_user/c.per_user-1),2) AS lift_pct
FROM r f, r c WHERE f.g='free_delivery' AND c.g='control';
```
