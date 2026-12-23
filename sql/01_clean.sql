-- Raw files are loaded by run_pipeline.py as tables raw_orders, stores, experiment, rider_cost, cost.
-- 1. Standardise: legacy_pos stamps are UTC ('...Z'), app stamps are IST. City spellings -> 4 cities.
CREATE OR REPLACE TABLE std AS
SELECT * EXCLUDE (created_at, city),
  CASE WHEN source_system='legacy_pos'
       THEN strptime(created_at,'%Y-%m-%dT%H:%M:%SZ') + INTERVAL '330 minutes'
       ELSE strptime(created_at,'%Y-%m-%d %H:%M:%S') END AS ts_ist,
  CASE lower(trim(city))
    WHEN 'bengaluru' THEN 'Bengaluru' WHEN 'bangalore' THEN 'Bengaluru' WHEN 'blr' THEN 'Bengaluru'
    WHEN 'mumbai' THEN 'Mumbai' WHEN 'bombay' THEN 'Mumbai'
    WHEN 'gurugram' THEN 'Gurugram' WHEN 'gurgaon' THEN 'Gurugram'
    WHEN 'hyderabad' THEN 'Hyderabad' WHEN 'hyd' THEN 'Hyderabad' END AS city
FROM raw_orders;

-- 2. De-duplicate on order_id (copies differ only in city spelling / source timezone).
CREATE OR REPLACE TABLE dedup AS
SELECT * FROM std QUALIFY row_number() OVER (PARTITION BY order_id ORDER BY source_system, ts_ist)=1;

-- 3. Drop test orders.
CREATE OR REPLACE TABLE nontest AS SELECT * FROM dedup WHERE NOT is_test;

-- 4. Refund rows are negative adjustments, not orders: net them onto the original order.
CREATE OR REPLACE TABLE refunds AS
SELECT regexp_replace(order_id,'-R$','') AS order_id, -sum(gmv) AS refund
FROM nontest WHERE status='REFUNDED' GROUP BY 1;

-- 5. Delivered orders with night flag and variable contribution.
CREATE OR REPLACE TABLE base AS
SELECT o.order_id, o.customer_id, o.store_id, o.city, o.ts_ist, o.gmv, o.discount, o.delivery_fee,
  o.promised_minutes, o.delivered_minutes, coalesce(r.refund,0) AS refund,
  hour(o.ts_ist) AS hr, hour(o.ts_ist)<4 AS is_night,
  o.ts_ist >= TIMESTAMP '2026-09-28' AS post_launch,
  date_diff('day', DATE '2026-08-03', CAST(o.ts_ist AS DATE))//7+1 AS week,
  e.experiment_group,
  c.gross_margin_on_goods*(o.gmv-o.discount)+o.delivery_fee AS net_revenue,
  rc.rider_cost_per_order AS rider_cost, c.packaging_cost_per_order AS packaging_cost,
  c.gross_margin_on_goods AS margin_rate
FROM nontest o
CROSS JOIN cost c
JOIN rider_cost rc ON rc.hour=hour(o.ts_ist)
LEFT JOIN refunds r USING(order_id)
LEFT JOIN experiment e USING(customer_id)
WHERE o.status='DELIVERED';

-- 6. Night store cost: every night-enabled store x every night since launch (empty nights included).
CREATE OR REPLACE TABLE store_nights AS
SELECT s.store_id, s.city, CAST(d.d AS DATE) AS night, c.night_store_cost_per_store_per_night_inr AS store_cost
FROM stores s CROSS JOIN cost c
CROSS JOIN range(TIMESTAMP '2026-09-28', (SELECT date_trunc('day',max(ts_ist))+INTERVAL 1 DAY FROM base), INTERVAL 1 DAY) d(d)
WHERE s.night_enabled;

-- 7. Order-level margin: store cost spread over that store-night's delivered orders.
CREATE OR REPLACE TABLE orders_clean AS
WITH n AS (SELECT store_id, CAST(ts_ist AS DATE) night, count(*) k FROM base WHERE is_night AND post_launch GROUP BY ALL)
SELECT b.*, coalesce(s.store_cost/n.k,0) AS store_cost,
  b.net_revenue-b.rider_cost-b.packaging_cost-coalesce(s.store_cost/n.k,0) AS cm,
  CASE WHEN b.hr<4 THEN '00-04 Night' WHEN b.hr<6 THEN '04-06 Early' WHEN b.hr<22 THEN '06-22 Day' ELSE '22-24 Late' END AS hour_band
FROM base b
LEFT JOIN n ON b.is_night AND b.post_launch AND n.store_id=b.store_id AND n.night=CAST(b.ts_ist AS DATE)
LEFT JOIN store_nights s ON s.store_id=n.store_id AND s.night=n.night;
