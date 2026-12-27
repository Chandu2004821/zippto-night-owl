CREATE OR REPLACE TABLE raw AS SELECT * FROM read_csv('data/orders.csv', types={'created_at':'VARCHAR'});
-- 1. timestamps: values ending in Z are UTC, so add 5h30m
-- 2. city spellings mapped to four names
CREATE OR REPLACE TABLE std AS SELECT * REPLACE (
  CASE lower(trim(city)) WHEN 'bombay' THEN 'Mumbai' WHEN 'mumbai' THEN 'Mumbai'
    WHEN 'bangalore' THEN 'Bengaluru' WHEN 'blr' THEN 'Bengaluru' WHEN 'bengaluru' THEN 'Bengaluru'
    WHEN 'gurgaon' THEN 'Gurugram' WHEN 'gurugram' THEN 'Gurugram'
    WHEN 'hyd' THEN 'Hyderabad' WHEN 'hyderabad' THEN 'Hyderabad' END AS city),
  CAST(replace(rtrim(created_at,'Z'),'T',' ') AS TIMESTAMP)
    + CASE WHEN created_at LIKE '%Z' THEN INTERVAL 330 MINUTE ELSE INTERVAL 0 MINUTE END AS ist
FROM raw;
-- 3. one row per order_id (refund rows have their own -R id)
CREATE OR REPLACE TABLE dedup AS SELECT * FROM std
 QUALIFY row_number() OVER (PARTITION BY order_id ORDER BY source_system)=1;
-- 4. drop test orders
CREATE OR REPLACE TABLE nt AS SELECT * FROM dedup WHERE NOT is_test;
-- 5. refunds become a positive amount on the original order
CREATE OR REPLACE TABLE refunds AS SELECT replace(order_id,'-R','') order_id, -sum(gmv) refund
 FROM nt WHERE status='REFUNDED' GROUP BY 1;
CREATE OR REPLACE TABLE orders AS
SELECT o.order_id,o.customer_id,o.store_id,o.city,o.ist,o.gmv,o.discount,o.delivery_fee,
  coalesce(r.refund,0) refund, o.delivered_minutes<=o.promised_minutes AS on_time,
  hour(o.ist)<4 AS is_night, o.ist>=TIMESTAMP '2026-09-28' AS since_launch,
  e.experiment_group, c.rider_cost_per_order rider_cost,
  0.22*(o.gmv-o.discount)+o.delivery_fee AS net_revenue,
  0.22*(o.gmv-o.discount)+o.delivery_fee-c.rider_cost_per_order-7 AS cm_before_store
FROM nt o LEFT JOIN refunds r USING(order_id)
LEFT JOIN read_csv('data/experiment_assignment.csv') e USING(customer_id)
JOIN read_csv('data/cost_rider_by_hour.csv') c ON c.hour=hour(o.ist)
WHERE o.status='DELIVERED';
-- every night-enabled store pays for every night since launch (56 nights)
CREATE OR REPLACE TABLE store_nights AS
SELECT s.store_id,s.city,d::DATE night,2300.0::DOUBLE cost
FROM read_csv('data/stores.csv') s,
 generate_series(DATE '2026-09-28',DATE '2026-11-22',INTERVAL 1 DAY) g(d) WHERE s.night_enabled;
