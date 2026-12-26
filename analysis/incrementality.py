"""Incrementality from the staggered rollout + week-21 Kolkata diagnosis.
Early cities (Bengaluru, Hyderabad, Pune, Chennai) got Boost 1 Jun 2026;
late cities (Mumbai, Delhi, Kolkata, Ahmedabad, Jaipur) on 27 Jul 2026.
City-level difference-in-differences, pre 6 Apr-31 May vs post 1 Jun-26 Jul,
while late cities are still untreated. Writes analysis/incrementality.json + charts."""
import duckdb, json, pathlib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
ROOT = pathlib.Path(__file__).resolve().parent.parent
con = duckdb.connect()
for t in ["orders","ad_clicks","ad_impressions","campaigns","restaurants","sessions","calendar"]:
    con.execute(f"CREATE VIEW {t} AS SELECT * FROM '{ROOT}/data_clean/{t}.parquet'")
con.execute((ROOT/"sql/00_clean_views.sql").read_text())
EARLY = "('Bengaluru','Hyderabad','Pune','Chennai')"
panel = con.execute(f"""
  SELECT city, order_date AS date, city IN {EARLY} AS early,
         sum(items_value_inr) gmv, count(*) orders
  FROM delivered GROUP BY city, order_date""").df()
def did(pre, post, y, log=False):
    import numpy as np
    d = panel[((panel.date>=pre[0])&(panel.date<=pre[1]))|((panel.date>=post[0])&(panel.date<=post[1]))].copy()
    d["post"] = d.date >= post[0]
    v = np.log(d[y]) if log else d[y]
    g = v.groupby([d.early, d.post]).mean().unstack()
    return float((g.loc[True,True]-g.loc[True,False])-(g.loc[False,True]-g.loc[False,False])), g
out = {}
for y in ["gmv","orders"]:
    est, g = did(("2026-04-06","2026-05-31"),("2026-06-01","2026-07-26"),y)
    out[f"did_{y}_per_city_day"] = est
    out[f"did_{y}_rel"] = est/float(g.loc[True,False])
    lest,_ = did(("2026-04-06","2026-05-31"),("2026-06-01","2026-07-26"),y,log=True)
    out[f"did_{y}_log_pct"] = float(__import__("math").exp(lest)-1)
placebo,_ = did(("2026-04-06","2026-05-03"),("2026-05-04","2026-05-31"),"gmv",log=True)
out["placebo_log"] = placebo
late,_ = did(("2026-06-29","2026-07-26"),("2026-07-27","2026-08-23"),"gmv",log=True)
out["late_wave_log_pct"] = float(__import__("math").exp(-late)-1)
spend = con.execute(f"""SELECT sum(cost_inr) FROM clicks_clean
  WHERE city IN {EARLY} AND click_ts>='2026-06-01' AND click_ts<'2026-07-27'""").fetchone()[0]
out["early_spend_window"] = spend
out["incremental_gmv_window"] = out["did_gmv_per_city_day"]*4*56
out["incremental_roas"] = out["incremental_gmv_window"]/spend
out["attributed_roas"] = con.execute(
  "SELECT (SELECT sum(items_value_inr) FROM attributed_orders)/(SELECT sum(cost_inr) FROM ad_clicks)").fetchone()[0]
# Restaurant-level DiD inside early cities (share shift vs market growth)
rest = con.execute(f"""
  WITH dates AS (SELECT unnest(generate_series(DATE '2026-04-06', DATE '2026-07-26', INTERVAL 1 DAY))::DATE AS date),
  base AS (SELECT restaurant_id, city, restaurant_id IN (SELECT restaurant_id FROM campaigns) AS boost
           FROM restaurants WHERE city IN {EARLY}),
  daily AS (SELECT restaurant_id, order_date, sum(items_value_inr) gmv FROM delivered GROUP BY 1,2)
  SELECT b.boost, d.date >= DATE '2026-06-01' AS post, avg(coalesce(daily.gmv,0)) gmv
  FROM base b CROSS JOIN dates d
  LEFT JOIN daily ON daily.restaurant_id=b.restaurant_id AND daily.order_date=d.date
  GROUP BY b.boost, post""").df()
g = rest.pivot(index="boost", columns="post", values="gmv")
out["restaurant_did_gmv_rel"] = float(((g.loc[True,True]-g.loc[True,False])-(g.loc[False,True]-g.loc[False,False]))/g.loc[True,False])
# Kolkata week 21
out["kolkata"] = con.execute("""
  SELECT week, status, count(*), sum(items_value_inr) FROM orders_clean
  WHERE city='Kolkata' AND week IN (20,21) GROUP BY week, status ORDER BY week, status""").fetchall()
out["kolkata_740"] = con.execute("""
  SELECT app_version, count(*), avg(CASE WHEN status='delivered' THEN 1.0 ELSE 0 END)
  FROM orders_clean WHERE city='Kolkata' AND week=21 GROUP BY app_version ORDER BY app_version""").fetchall()
out["kolkata_rain"] = con.execute("""
  SELECT CASE WHEN CAST(date AS DATE) < DATE '2026-08-24' THEN 20 ELSE 21 END wk, sum(rain_mm)
  FROM calendar WHERE city='Kolkata' AND CAST(date AS DATE) BETWEEN DATE '2026-08-17' AND DATE '2026-08-30' GROUP BY wk ORDER BY wk""").fetchall()
(ROOT/"analysis/incrementality.json").write_text(json.dumps(out, indent=1, default=str))
print(json.dumps(out, indent=1, default=str))
# Charts
plt.rcParams.update({"font.size":10,"axes.spines.top":False,"axes.spines.right":False})
panel["week"] = ((panel.date - panel.date.min()).dt.days//7)+1
wk = panel.groupby(["early","week"]).gmv.mean().unstack(0)
fig, ax = plt.subplots(figsize=(7,3.2))
ax.plot(wk.index, wk[True]/1e5, label="Early cities (Boost 1 Jun)", color="#c0392b", lw=2)
ax.plot(wk.index, wk[False]/1e5, label="Late cities (Boost 27 Jul)", color="#2e6da4", lw=2)
ax.axvline(8.5, color="grey", ls="--"); ax.axvline(16.5, color="grey", ls=":")
ax.set_xlabel("Week (week 1 = 6-12 Apr)"); ax.set_ylabel("Delivered GMV / city / day (₹ lakh)")
ax.set_title("Staggered rollout: early vs late cities"); ax.legend(frameon=False, fontsize=8)
fig.tight_layout(); fig.savefig(ROOT/"report/chart_rollout.png", dpi=200)
fig, ax = plt.subplots(figsize=(4.2,3.2))
ax.bar(["Sales' attributed\nROAS (24h last-click)","Incremental ROAS\n(city DiD)"],[out["attributed_roas"],out["incremental_roas"]],color=["#95a5a6","#c0392b"])
ax.axhline(1,color="grey",ls="--"); ax.set_ylabel("₹ GMV per ₹1 ad spend")
ax.set_title("Attributed 3.1x vs incremental ~0.5x")
for i,v in enumerate([out["attributed_roas"],out["incremental_roas"]]): ax.text(i,v+0.07,f"{v:.2f}x",ha="center")
fig.tight_layout(); fig.savefig(ROOT/"report/chart_roas.png", dpi=200)
kol = con.execute("SELECT week, sum(items_value_inr)/1e5 FROM delivered WHERE city='Kolkata' AND week BETWEEN 14 AND 26 GROUP BY week ORDER BY week").fetchall()
fig, ax = plt.subplots(figsize=(7,3.2))
ax.bar([r[0] for r in kol],[r[1] for r in kol],color=["#c0392b" if r[0]==21 else "#2e6da4" for r in kol])
ax.set_xlabel("Week"); ax.set_ylabel("Kolkata delivered GMV (₹ lakh)")
ax.set_title("Kolkata week 21 dip (-20.9% vs week 20)")
fig.tight_layout(); fig.savefig(ROOT/"report/chart_kolkata.png", dpi=200)
print("charts written")
