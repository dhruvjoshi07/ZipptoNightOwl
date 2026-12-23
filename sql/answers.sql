-- Run after `python -m src.build_report` with DuckDB from the repository root.
CREATE OR REPLACE VIEW cleaned_orders AS
SELECT * FROM read_csv_auto('data/processed/cleaned_orders.csv', header = true);

CREATE OR REPLACE VIEW launch_orders AS
SELECT * FROM cleaned_orders WHERE since_launch;

CREATE OR REPLACE VIEW store_nights AS
SELECT * FROM read_csv_auto('data/processed/store_nights.csv', header = true);

CREATE OR REPLACE VIEW assignments AS
SELECT * FROM read_csv_auto('data/processed/experiment_assignment.csv', header = true);

-- Q1: delivered orders after cleaning, all 16 weeks.
SELECT COUNT(*) AS delivered_orders FROM cleaned_orders;

-- Q2: net GMV by city since launch, ranked high to low.
SELECT city, SUM(gmv - refunded_gmv) AS net_gmv_inr
FROM launch_orders
GROUP BY city
ORDER BY net_gmv_inr DESC;

-- Q3: share of launch-period delivered orders placed at 00:00-03:59 IST.
SELECT 100.0 * COUNT(*) FILTER (WHERE night) / COUNT(*) AS night_order_share_pct
FROM launch_orders;

-- Q4: gross GMV average order value by night/day.
SELECT
  AVG(gmv) FILTER (WHERE night) AS night_aov_inr,
  AVG(gmv) FILTER (WHERE NOT night) AS day_aov_inr
FROM launch_orders;

-- Q5: delivery within promised minutes by night/day.
SELECT
  100.0 * AVG((delivered_minutes <= promised_minutes)::INT) FILTER (WHERE night) AS night_on_time_pct,
  100.0 * AVG((delivered_minutes <= promised_minutes)::INT) FILTER (WHERE NOT night) AS day_on_time_pct
FROM launch_orders;

-- Q6: total night store cost includes enabled store-nights with zero orders.
WITH night_overhead AS (
  SELECT SUM(store_cost) AS total_cost
  FROM store_nights
  WHERE date <= (SELECT MAX(date) FROM launch_orders)
),
band_margin AS (
  SELECT
    night,
    SUM(margin_before_store) AS variable_margin,
    COUNT(*) AS order_count
  FROM launch_orders
  GROUP BY night
)
SELECT
  CASE WHEN night THEN 'Night' ELSE 'Day' END AS period,
  (variable_margin - CASE WHEN night THEN total_cost ELSE 0 END) / order_count AS margin_per_order_inr
FROM band_margin
CROSS JOIN night_overhead
ORDER BY night DESC;

-- Q7: city with the most negative contribution margin per night order.
WITH city_night AS (
  SELECT city, COUNT(*) AS order_count, SUM(margin_before_store) AS variable_margin
  FROM launch_orders
  WHERE night
  GROUP BY city
),
city_cost AS (
  SELECT city, SUM(store_cost) AS store_cost
  FROM store_nights
  WHERE date <= (SELECT MAX(date) FROM launch_orders)
  GROUP BY city
)
SELECT
  n.city,
  (n.variable_margin - c.store_cost) / n.order_count AS night_margin_per_order_inr
FROM city_night n
JOIN city_cost c USING (city)
ORDER BY night_margin_per_order_inr
LIMIT 1;

-- Q8: repeat rate among customers with at least one night order.
WITH night_counts AS (
  SELECT customer_id, COUNT(*) AS night_orders
  FROM launch_orders
  WHERE night
  GROUP BY customer_id
)
SELECT 100.0 * COUNT(*) FILTER (WHERE night_orders >= 2) / COUNT(*) AS night_repeat_rate_pct
FROM night_counts;

-- Q9: linked refunded GMV as a percentage of delivered GMV by night/day.
SELECT
  100.0 * SUM(refunded_gmv) FILTER (WHERE night) / SUM(gmv) FILTER (WHERE night) AS night_refund_rate_pct,
  100.0 * SUM(refunded_gmv) FILTER (WHERE NOT night) / SUM(gmv) FILTER (WHERE NOT night) AS day_refund_rate_pct
FROM launch_orders;

-- Q10: extra raw order rows removed by order_id de-duplication.
SELECT COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_rows_removed
FROM read_csv_auto('data/raw/orders.csv', all_varchar = true);

-- Q11: raw timestamps explicitly marked UTC (the supplied data uses the Z suffix).
SELECT COUNT(*) FILTER (WHERE ends_with(created_at, 'Z')) AS raw_utc_timestamp_rows
FROM read_csv_auto('data/raw/orders.csv', all_varchar = true);

-- Q12: night orders per assigned user and free-delivery lift.
WITH per_user AS (
  SELECT
    a.experiment_group,
    a.customer_id,
    COUNT(o.order_id) FILTER (WHERE o.night) AS night_orders
  FROM assignments a
  LEFT JOIN launch_orders o USING (customer_id)
  GROUP BY a.experiment_group, a.customer_id
),
group_rates AS (
  SELECT experiment_group, AVG(night_orders) AS night_orders_per_assigned_user
  FROM per_user
  GROUP BY experiment_group
)
SELECT
  MAX(night_orders_per_assigned_user) FILTER (WHERE experiment_group = 'free_delivery') AS free_delivery,
  MAX(night_orders_per_assigned_user) FILTER (WHERE experiment_group = 'control') AS control,
  100.0 * (
    MAX(night_orders_per_assigned_user) FILTER (WHERE experiment_group = 'free_delivery')
    / MAX(night_orders_per_assigned_user) FILTER (WHERE experiment_group = 'control') - 1
  ) AS lift_pct
FROM group_rates;

-- Bonus: daytime order frequency, gross GMV and daytime conversion by randomized assignment.
WITH per_user AS (
  SELECT
    a.experiment_group,
    a.customer_id,
    COUNT(o.order_id) FILTER (WHERE NOT o.night) AS day_orders,
    COALESCE(SUM(o.gmv) FILTER (WHERE NOT o.night), 0) AS day_gmv
  FROM assignments a
  LEFT JOIN launch_orders o USING (customer_id)
  GROUP BY a.experiment_group, a.customer_id
)
SELECT
  experiment_group,
  COUNT(*) AS assigned_users,
  AVG(day_orders) AS day_orders_per_assigned_user,
  AVG(day_gmv) AS gross_day_gmv_per_assigned_user,
  AVG((day_orders > 0)::INT) AS daytime_conversion
FROM per_user
GROUP BY experiment_group
ORDER BY experiment_group;

-- Bonus: observational daytime behavior among assigned users with/without any night order.
-- This cohort contrast is not a causal estimate because the cohort is defined post-assignment.
WITH per_user AS (
  SELECT
    a.customer_id,
    COUNT(o.order_id) FILTER (WHERE o.night) AS night_orders,
    COUNT(o.order_id) FILTER (WHERE NOT o.night) AS day_orders,
    COALESCE(SUM(o.gmv) FILTER (WHERE NOT o.night), 0) AS day_gmv
  FROM assignments a
  LEFT JOIN launch_orders o USING (customer_id)
  GROUP BY a.customer_id
)
SELECT
  CASE WHEN night_orders > 0 THEN '1+ night orders' ELSE 'No night order' END AS cohort,
  COUNT(*) AS assigned_users,
  AVG(day_orders) AS day_orders_per_user,
  AVG(day_gmv) AS gross_day_gmv_per_user,
  AVG((day_orders > 0)::INT) AS daytime_conversion
FROM per_user
GROUP BY cohort
ORDER BY cohort;

-- Full-cost reconciliation; per-user denominator includes every assigned experiment user.
WITH night_overhead AS (
  SELECT SUM(store_cost) AS total_cost
  FROM store_nights
  WHERE date <= (SELECT MAX(date) FROM launch_orders)
),
periods AS (
  SELECT
    CASE WHEN night THEN 'Night' ELSE 'Day' END AS period,
    night,
    COUNT(*) AS order_count,
    SUM(margin_before_store) AS variable_margin
  FROM launch_orders
  GROUP BY night
  UNION ALL
  SELECT
    'All launch orders',
    TRUE,
    COUNT(*),
    SUM(margin_before_store)
  FROM launch_orders
)
SELECT
  period,
  order_count,
  variable_margin,
  CASE WHEN night THEN total_cost ELSE 0 END AS night_store_cost,
  variable_margin - CASE WHEN night THEN total_cost ELSE 0 END AS fully_loaded_margin,
  (variable_margin - CASE WHEN night THEN total_cost ELSE 0 END) / order_count
    AS fully_loaded_margin_per_order,
  (variable_margin - CASE WHEN night THEN total_cost ELSE 0 END)
    / (SELECT COUNT(DISTINCT customer_id) FROM assignments)
    AS fully_loaded_margin_per_assigned_user
FROM periods
CROSS JOIN night_overhead
ORDER BY period;
