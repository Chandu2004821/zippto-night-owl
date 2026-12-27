-- Q1
SELECT count(*) delivered_orders FROM orders;
-- Q2
SELECT city, round(sum(gmv-refund),2) net_gmv FROM orders WHERE since_launch GROUP BY 1 ORDER BY 2 DESC;
-- Q3
SELECT round(100*avg(is_night::INT),2) night_share_pct FROM orders WHERE since_launch;
-- Q4
SELECT is_night, round(avg(gmv),2) aov FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
-- Q5
SELECT is_night, round(100*avg(on_time::INT),2) on_time_pct FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
-- Q6
SELECT is_night, round((sum(cm_before_store) - CASE WHEN is_night THEN (SELECT sum(cost) FROM store_nights) ELSE 0 END)/count(*),2) cm_per_order
FROM orders WHERE since_launch GROUP BY is_night ORDER BY 1 DESC;
-- Q7
WITH s AS (SELECT city,sum(cost) cost FROM store_nights GROUP BY 1)
SELECT city, round((sum(cm_before_store)-any_value(cost))/count(*),2) night_cm_per_order
FROM orders JOIN s USING(city) WHERE since_launch AND is_night GROUP BY 1 ORDER BY 2;
-- Q8
SELECT round(100*avg((n>=2)::INT),2) night_repeat_pct FROM
 (SELECT customer_id,count(*) n FROM orders WHERE since_launch AND is_night GROUP BY 1);
-- Q9
SELECT is_night, round(100*sum(refund)/sum(gmv),3) refund_rate_pct FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
-- Q10
SELECT (SELECT count(*) FROM raw)-(SELECT count(*) FROM dedup) duplicate_rows_removed;
-- Q11
SELECT count(*) utc_rows FROM raw WHERE created_at LIKE '%Z';
-- Q12
WITH u AS (SELECT experiment_group g,count(*) users FROM read_csv('data/experiment_assignment.csv') GROUP BY 1),
n AS (SELECT experiment_group g,count(*) orders FROM orders WHERE since_launch AND is_night GROUP BY 1),
r AS (SELECT g,orders*1.0/users x FROM u JOIN n USING(g))
SELECT f.x free_delivery, c.x control, 100*(f.x/c.x-1) lift_pct FROM r f, r c WHERE f.g='free_delivery' AND c.g='control';
