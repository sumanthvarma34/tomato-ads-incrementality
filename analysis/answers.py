"""Answer the 15 business questions in DuckDB SQL over the cleaned parquet.
Writes analysis/results.json (also used by the dashboard and readout)."""
import duckdb, json, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
con = duckdb.connect()
for t in ["orders","ad_clicks","ad_impressions","campaigns","restaurants","sessions","calendar"]:
    con.execute(f"CREATE VIEW {t} AS SELECT * FROM '{ROOT}/data_clean/{t}.parquet'")
con.execute((ROOT/"sql/00_clean_views.sql").read_text())
def q(sql):
    return con.execute(sql).fetchall()
def one(sql):
    return q(sql)[0]
R = {}
R["q1_gmv"] = one("SELECT sum(items_value_inr), count(*) FROM delivered")
R["q1_gmv_all_status"] = one("SELECT sum(items_value_inr) FROM orders_clean")[0]
R["q2_restaurants_boost"] = one("SELECT count(DISTINCT restaurant_id) FROM campaigns")[0]
R["q3_ctr"] = one("""SELECT (SELECT count(*) FROM ad_clicks)*1.0/sum(impressions),
                      (SELECT count(*) FROM ad_clicks)*1.0/sum(viewable_impressions),
                      sum(impressions), sum(viewable_impressions), (SELECT count(*) FROM ad_clicks)
                      FROM ad_impressions""")
R["q4_click_to_order"] = one("""SELECT count(DISTINCT click_id)*1.0/(SELECT count(*) FROM ad_clicks),
                                 count(DISTINCT click_id), count(*) FROM attributed_orders""")
R["q5_spend"] = one("SELECT sum(cost_inr), count(*) FROM ad_clicks")
R["q6_roas_sales"] = one("""SELECT (SELECT sum(items_value_inr) FROM attributed_orders)/(SELECT sum(cost_inr) FROM ad_clicks),
                             (SELECT sum(items_value_inr) FROM attributed_orders)""")
R["q7_city_ctr"] = q("""WITH imp AS (SELECT city, sum(impressions) imp, sum(viewable_impressions) vimp FROM impressions_clean GROUP BY city),
    clk AS (SELECT city, count(*) clicks FROM clicks_clean GROUP BY city)
    SELECT imp.city, clk.clicks*1.0/imp.imp, clk.clicks*1.0/imp.vimp, clk.clicks, imp.imp
    FROM imp JOIN clk USING(city) ORDER BY 2 DESC""")
R["q8_cuisine_conv"] = q("""SELECT r.cuisine,
    count(DISTINCT a.click_id)*1.0/count(DISTINCT k.click_id) AS conv
    FROM clicks_clean k JOIN restaurants r USING(restaurant_id)
    LEFT JOIN attributed_orders a ON a.click_id=k.click_id
    GROUP BY r.cuisine ORDER BY conv DESC""")
R["q9_aov"] = q("""SELECT CASE WHEN restaurant_id IN (SELECT restaurant_id FROM campaigns) THEN 'boost' ELSE 'non-boost' END grp,
    avg(items_value_inr), count(*) FROM delivered WHERE order_ts >= '2026-06-01' GROUP BY grp ORDER BY grp""")
R["q9_aov_pre"] = q("""SELECT CASE WHEN restaurant_id IN (SELECT restaurant_id FROM campaigns) THEN 'boost' ELSE 'non-boost' END grp,
    avg(items_value_inr), count(*) FROM delivered WHERE order_ts < '2026-06-01' GROUP BY grp ORDER BY grp""")
R["q10_kolkata"] = q("""SELECT week, sum(items_value_inr), count(*) FROM delivered
                        WHERE city='Kolkata' GROUP BY week ORDER BY week""")
R["q11_status"] = q("""SELECT status, count(*), count(*)*1.0/(SELECT count(*) FROM orders_clean)
                       FROM orders_clean GROUP BY status ORDER BY count(*) DESC""")
R["q12_top_spender"] = one("""SELECT k.restaurant_id, r.name, r.city, sum(k.cost_inr) spend, count(*) clicks
    FROM ad_clicks k JOIN restaurants r USING(restaurant_id)
    GROUP BY k.restaurant_id, r.name, r.city ORDER BY spend DESC LIMIT 1""")
R["q13_top10_share"] = one("""WITH s AS (SELECT restaurant_id, sum(cost_inr) spend FROM ad_clicks GROUP BY 1),
    ranked AS (SELECT spend, row_number() OVER (ORDER BY spend DESC) rn, count(*) OVER () n FROM s)
    SELECT sum(spend) FILTER (rn <= ceil(n*0.1)) / sum(spend), ceil(max(n)*0.1) FROM ranked""")
R["q14_week21"] = q("""SELECT week, sum(items_value_inr) FROM delivered WHERE week IN (20,21) GROUP BY week ORDER BY week""")
R["q15_customers"] = one("SELECT count(DISTINCT customer_id) FROM attributed_orders")[0]
R["q15_customers_ever"] = one("""SELECT count(DISTINCT k.customer_id) FROM ad_clicks k
    JOIN delivered d ON d.customer_id=k.customer_id AND d.restaurant_id=k.restaurant_id
    AND d.order_ts >= k.click_ts""")[0]
R["city_gmv"] = q("SELECT city, sum(items_value_inr), count(*) FROM delivered GROUP BY city ORDER BY 2 DESC")
R["weekly_gmv"] = q("SELECT week, sum(items_value_inr), count(*) FROM delivered GROUP BY week ORDER BY week")
R["weekly_city_gmv"] = q("SELECT city, week, sum(items_value_inr) FROM delivered GROUP BY city, week ORDER BY city, week")
R["spend_by_objective"] = q("SELECT objective, sum(cost_inr), count(*) FROM clicks_clean GROUP BY objective")
R["kolkata_wk21"] = q("""SELECT app_version, status, count(*), sum(items_value_inr) FROM orders_clean
    WHERE city='Kolkata' AND week IN (20,21) GROUP BY app_version, status ORDER BY app_version, status""")
def conv(x):
    if isinstance(x, (list, tuple)): return [conv(v) for v in x]
    if hasattr(x, "item"): return x.item()
    return x
out = {k: conv(v) for k, v in R.items()}
(ROOT/"analysis/results.json").write_text(json.dumps(out, indent=1, default=str))
print(json.dumps(out, indent=1, default=str)[:6000])
