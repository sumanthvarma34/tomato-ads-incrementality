-- Clean layer. Decisions (see METRIC_DECISIONS.md):
-- * orders: 1,200 duplicate order_id rows in the raw export are removed (keep first).
-- * city: aliases (Bangalore/Bombay/Calcutta/New Delhi, 369 rows) normalised to the
--   restaurant's city, which is the system of record.
-- * GMV = items_value_inr on DELIVERED orders only (excl. delivery fee, before discount).
-- * week = Mon-Sun calendar week, week 1 = 6-12 Apr 2026 (dataset starts Mon 6 Apr).
-- * attribution = last Boost click by same customer at same restaurant within 24h
--   before a delivered order (this reproduces sales' claimed ~3x ROAS: 3.12x).
CREATE OR REPLACE VIEW orders_clean AS
SELECT o.order_id, o.restaurant_id, o.customer_id, r.city AS city,
       o.order_ts, CAST(o.order_ts AS DATE) AS order_date,
       (date_diff('day', DATE '2026-04-06', CAST(o.order_ts AS DATE)) // 7) + 1 AS week,
       o.platform, o.app_version, o.payment_method,
       o.items_value_inr, o.delivery_fee_inr, o.discount_inr, o.status
FROM (SELECT * FROM orders QUALIFY row_number() OVER (PARTITION BY order_id) = 1) o
JOIN restaurants r USING (restaurant_id);

CREATE OR REPLACE VIEW delivered AS SELECT * FROM orders_clean WHERE status = 'delivered';

CREATE OR REPLACE VIEW clicks_clean AS
SELECT k.*, r.city, r.cuisine, c.objective
FROM ad_clicks k
JOIN restaurants r USING (restaurant_id)
JOIN campaigns c USING (campaign_id);

CREATE OR REPLACE VIEW impressions_clean AS
SELECT i.*, c.restaurant_id, r.city, r.cuisine, c.objective
FROM ad_impressions i
JOIN campaigns c USING (campaign_id)
JOIN restaurants r ON r.restaurant_id = c.restaurant_id;

-- Last-click attribution, 24h window, delivered orders only.
CREATE OR REPLACE VIEW attributed_orders AS
SELECT order_id, restaurant_id, customer_id, order_ts, items_value_inr, click_id, click_ts, cost_inr
FROM (
  SELECT d.order_id, d.restaurant_id, d.customer_id, d.order_ts, d.items_value_inr,
         k.click_id, k.click_ts, k.cost_inr,
         row_number() OVER (PARTITION BY d.order_id ORDER BY k.click_ts DESC) AS rn
  FROM delivered d
  JOIN ad_clicks k
    ON k.customer_id = d.customer_id
   AND k.restaurant_id = d.restaurant_id
   AND k.click_ts <= d.order_ts
   AND k.click_ts >= d.order_ts - INTERVAL 24 HOUR
) WHERE rn = 1;
