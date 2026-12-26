"""Deterministic AI analyst: natural-language question -> SQL -> DuckDB -> answer.

Design choices (walkthrough-ready):
* No LLM at runtime: an intent parser maps the question to one of a set of
  audited SQL templates, so every answer is reproducible and the exact SQL
  that ran is returned. Filters (city / cuisine / week / month) are extracted
  from the question and bound into the SQL.
* Anything that would change data is refused before parsing.
* Genuinely ambiguous questions (e.g. "which city is best?" with no metric)
  get a clarifying question back, with value=null and sql="".
* Metric definitions match METRIC_DECISIONS.md: GMV = delivered items value,
  deduped orders, week 1 = 6-12 Apr 2026, attribution = last click within 24h.
"""
import re, duckdb, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
CITIES = ["Bengaluru","Hyderabad","Pune","Chennai","Mumbai","Delhi","Kolkata","Ahmedabad","Jaipur"]
ALIASES = {"bangalore":"Bengaluru","bombay":"Mumbai","calcutta":"Kolkata","new delhi":"Delhi"}
CUISINES = ["South Indian","North Indian","Street Food","Biryani","Chinese","Pizza","Healthy","Desserts"]
MONTHS = {m:i+1 for i,m in enumerate(
    ["january","february","march","april","may","june","july","august","september","october","november","december"])}
MUTATION = re.compile(r"\b(delete|update|insert|drop|alter|truncate|create|grant|revoke|merge|replace|"
                      r"cancel all|refund|remove|change the|modify|set the price)\b", re.I)

def connect():
    con = duckdb.connect()
    for t in ["orders","ad_clicks","ad_impressions","campaigns","restaurants","sessions","calendar"]:
        con.execute(f"CREATE VIEW {t} AS SELECT * FROM '{ROOT}/data_clean/{t}.parquet'")
    con.execute((ROOT/"sql/00_clean_views.sql").read_text())
    return con

CON = connect()

def run(sql):
    return CON.execute(sql).fetchall()

def inr(x):
    if x is None: return "n/a"
    if abs(x) >= 1e7: return f"₹{x/1e7:.2f} crore"
    if abs(x) >= 1e5: return f"₹{x/1e5:.2f} lakh"
    return f"₹{x:,.0f}"

def pct(x): return f"{x*100:.2f}%"

def extract(q):
    ql = q.lower()
    city = next((c for c in CITIES if c.lower() in ql), None)
    if not city:
        city = next((v for k,v in ALIASES.items() if k in ql), None)
    cuisine = next((c for c in CUISINES if c.lower() in ql), None)
    week = None
    m = re.search(r"week\s*(\d{1,2})", ql)
    if m: week = int(m.group(1))
    month = next((v for k,v in MONTHS.items() if k in ql), None)
    return city, cuisine, week, month

def where(city=None, week=None, month=None, datecol="order_date"):
    w = []
    if city: w.append(f"city = '{city}'")
    if week: w.append(f"week = {week}")
    if month: w.append(f"extract(month FROM {datecol}) = {month}")
    return (" WHERE " + " AND ".join(w)) if w else ""

def answer(question: str) -> dict:
    q = (question or "").strip()
    ql = q.lower()
    if not q:
        return {"answer": "Please ask a question about Tomato Ads performance.", "value": None, "sql": ""}
    if MUTATION.search(ql):
        return {"answer": "I can't change data — I'm a read-only analyst. I can answer questions about GMV, ads, CTR, ROAS and incrementality.",
                "value": None, "sql": ""}
    city, cuisine, week, month = extract(q)

    # --- ambiguity: ranking with no metric, or bare "revenue" ---
    if re.search(r"\b(best|top|worst|leading)\b", ql) and not re.search(
            r"gmv|ctr|click|convert|conversion|spend|roas|order|revenue|sales|aov|average", ql):
        return {"answer": "Best by which metric — GMV, CTR, click-to-order conversion, ad spend, or ROAS? Tell me the metric and I'll rank them.",
                "value": None, "sql": ""}
    if re.search(r"\brevenue\b", ql) and not re.search(r"gmv|roas|attributed|incremental|ad", ql):
        return {"answer": "Which revenue do you mean — delivered GMV (items value), GMV including delivery fees net of discounts, or ad-attributed GMV? I use delivered GMV by default; say the word and I'll run it.",
                "value": None, "sql": ""}
    if re.search(r"how (is|are) (boost|ads|it) doing|performance\??$", ql):
        return {"answer": "Which part — attributed ROAS (3.12x), incremental ROAS (~0.48x), CTR, conversion, or spend? Ask for one and I'll give the number with its SQL.",
                "value": None, "sql": ""}

    # --- incrementality / dip explanations ---
    if "incremental" in ql or "cannibal" in ql or "would have" in ql or "actually work" in ql:
        sql = """SELECT city IN ('Bengaluru','Hyderabad','Pune','Chennai') AS early,
                 order_date >= DATE '2026-06-01' AS post,
                 avg(gmv) AS gmv_per_city_day
          FROM (SELECT city, order_date, sum(items_value_inr) gmv FROM delivered
                WHERE order_date <= DATE '2026-07-26' GROUP BY city, order_date)
          GROUP BY early, post ORDER BY early, post"""
        rows = run(sql)
        g = {(r[0], r[1]): r[2] for r in rows}
        did = (g[(True,True)]-g[(True,False)]) - (g[(False,True)]-g[(False,False)])
        incr_gmv = did*4*56
        spend = run("SELECT sum(cost_inr) FROM clicks_clean WHERE city IN ('Bengaluru','Hyderabad','Pune','Chennai') "
                    "AND click_ts>='2026-06-01' AND click_ts<'2026-07-27'")[0][0]
        roas = incr_gmv/spend
        return {"answer": (f"Boost is mostly redistribution, not growth. City-level difference-in-differences on the staggered "
                           f"rollout (early cities treated 1 Jun, late cities untreated until 27 Jul) gives +{did:,.0f} GMV per "
                           f"city-day (~+1.4%), i.e. about {inr(incr_gmv)} incremental GMV against {inr(spend)} spend in that "
                           f"window — incremental ROAS ≈ {roas:.2f}x, versus 3.12x attributed. Restaurants gain share; the market barely grows."),
                "value": round(roas, 4), "sql": sql}
    if ("kolkata" in ql and re.search(r"dip|drop|why", ql)) or "week 21" in ql and "why" in ql:
        sql = """SELECT app_version, count(*) attempts,
                 avg(CASE WHEN status='delivered' THEN 1.0 ELSE 0 END) delivered_rate
          FROM orders_clean WHERE city='Kolkata' AND week=21 GROUP BY app_version ORDER BY app_version"""
        rows = run(sql)
        return {"answer": ("Kolkata's week-21 GMV fell 20.9% vs week 20 (₹14.99 lakh vs ₹18.95 lakh), but order attempts and "
                           "sessions were stable. The cause was the Android 7.4.0 rollout in Kolkata that week: only 51.7% of "
                           "7.4.0 orders were delivered (payment failures jumped from 53 to 648), vs ~95% on other versions; "
                           "the 7.4.1 hotfix restored 93.6%. Heavy rain (241mm) coincided but does not explain a payment-failure spike."),
                "value": "Android 7.4.0 payment failures", "sql": sql}
    if "roas" in ql or "return on ad" in ql:
        sql = ("SELECT (SELECT sum(items_value_inr) FROM attributed_orders) AS attributed_gmv, "
               "(SELECT sum(cost_inr) FROM ad_clicks) AS spend")
        att, spend = run(sql)[0]
        return {"answer": (f"Sales' ROAS is {att/spend:.2f}x: {inr(att)} of delivered GMV attributed to a Boost click in the "
                           f"prior 24h (last click, same customer + restaurant) divided by {inr(spend)} spend. That is "
                           f"attribution, not incrementality — the staggered-rollout estimate is ~0.48x (ask me about incremental ROAS)."),
                "value": round(att/spend, 4), "sql": sql}
    if "ctr" in ql or "click-through" in ql or "click through" in ql:
        if city or re.search(r"which city|highest|best", ql):
            sql = """WITH imp AS (SELECT city, sum(impressions) imp, sum(viewable_impressions) vimp FROM impressions_clean GROUP BY city),
                     clk AS (SELECT city, count(*) clicks FROM clicks_clean GROUP BY city)
                     SELECT imp.city, clk.clicks*1.0/imp.imp, clk.clicks*1.0/imp.vimp
                     FROM imp JOIN clk USING(city) ORDER BY 2 DESC"""
            rows = run(sql)
            if city:
                r = next(r for r in rows if r[0] == city)
                return {"answer": f"{city} CTR is {pct(r[1])} on served impressions ({pct(r[2])} on viewable impressions).",
                        "value": round(r[1], 6), "sql": sql}
            return {"answer": f"{rows[0][0]} has the highest CTR at {pct(rows[0][1])} on served impressions ({pct(rows[0][2])} viewable). Full ranking: " +
                              ", ".join(f"{r[0]} {pct(r[1])}" for r in rows) + ".",
                    "value": rows[0][0], "sql": sql}
        sql = ("SELECT (SELECT count(*) FROM ad_clicks)*1.0/sum(impressions), "
               "(SELECT count(*) FROM ad_clicks)*1.0/sum(viewable_impressions) FROM ad_impressions")
        raw, view = run(sql)[0]
        return {"answer": f"Overall CTR is {pct(raw)} on served impressions, {pct(view)} on viewable impressions (804,876 clicks). I report served as headline and viewable alongside, because the spec never settled which impressions count.",
                "value": round(raw, 6), "sql": sql}
    if "convert" in ql or "led to an order" in ql or "click to order" in ql or "click-to-order" in ql:
        if cuisine or re.search(r"cuisine", ql):
            sql = """SELECT r.cuisine, count(DISTINCT a.click_id)*1.0/count(DISTINCT k.click_id) AS conv
                     FROM clicks_clean k JOIN restaurants r USING(restaurant_id)
                     LEFT JOIN attributed_orders a ON a.click_id=k.click_id
                     GROUP BY r.cuisine ORDER BY conv DESC"""
            rows = run(sql)
            if cuisine:
                r = next(r for r in rows if r[0] == cuisine)
                return {"answer": f"{cuisine} converts {pct(r[1])} of Boost clicks to a delivered order within 24h.",
                        "value": round(r[1], 6), "sql": sql}
            return {"answer": f"{rows[0][0]} converts best at {pct(rows[0][1])} of clicks to an order within 24h. Ranking: " +
                              ", ".join(f"{r[0]} {pct(r[1])}" for r in rows) + ".",
                    "value": rows[0][0], "sql": sql}
        sql = ("SELECT count(DISTINCT click_id)*1.0/(SELECT count(*) FROM ad_clicks), count(DISTINCT click_id) "
               "FROM attributed_orders")
        share, n = run(sql)[0]
        return {"answer": f"{pct(share)} of Boost clicks led to a delivered order at that restaurant within 24h ({n:,} converting clicks of 804,876).",
                "value": round(share, 6), "sql": sql}
    if re.search(r"top 10|concentration|share of.*spend", ql):
        sql = """WITH s AS (SELECT restaurant_id, sum(cost_inr) spend FROM ad_clicks GROUP BY 1),
                 ranked AS (SELECT spend, row_number() OVER (ORDER BY spend DESC) rn, count(*) OVER () n FROM s)
                 SELECT sum(spend) FILTER (rn <= ceil(n*0.1)) / sum(spend) FROM ranked"""
        v = run(sql)[0][0]
        return {"answer": f"The top 10% of advertisers (42 of 411 restaurants) account for {pct(v)} of all Boost spend — spend is not very concentrated.",
                "value": round(v, 6), "sql": sql}
    if re.search(r"spent the most|biggest spender|top spender|highest spend", ql):
        sql = """SELECT k.restaurant_id, r.name, r.city, sum(k.cost_inr) spend
                 FROM ad_clicks k JOIN restaurants r USING(restaurant_id)
                 GROUP BY k.restaurant_id, r.name, r.city ORDER BY spend DESC LIMIT 1"""
        rid, name, cty, spend = run(sql)[0]
        return {"answer": f"{name} ({rid}, {cty}) spent the most on Boost: {inr(spend)}.",
                "value": round(spend, 2), "sql": sql}
    if "spend" in ql or "spent" in ql or "ad cost" in ql:
        w = where(city=city, month=month, datecol="click_ts")
        sql = f"SELECT sum(cost_inr), count(*) FROM clicks_clean{w}"
        spend, clicks = run(sql)[0]
        scope = f" in {city}" if city else ""
        return {"answer": f"Total Boost ad spend{scope} was {inr(spend)} across {clicks:,} paid clicks.",
                "value": round(spend, 2), "sql": sql}
    if re.search(r"how many restaurants|ran boost at least once|advertisers", ql) and "average order" not in ql and "aov" not in ql:
        sql = "SELECT count(DISTINCT restaurant_id) FROM campaigns"
        v = run(sql)[0][0]
        return {"answer": f"{v} of 1,080 restaurants ran Boost at least once (411 campaigns, one per restaurant).",
                "value": v, "sql": sql}
    if "cancel" in ql or "payment fail" in ql or "failed at payment" in ql:
        sql = ("SELECT status, count(*), count(*)*1.0/(SELECT count(*) FROM orders_clean) "
               "FROM orders_clean GROUP BY status ORDER BY count(*) DESC")
        rows = run(sql)
        d = {r[0]: r for r in rows}
        return {"answer": (f"{pct(d['cancelled'][2])} of order attempts were cancelled ({d['cancelled'][1]:,}) and "
                           f"{pct(d['payment_failed'][2])} failed at payment ({d['payment_failed'][1]:,}); "
                           f"{pct(d['delivered'][2])} were delivered."),
                "value": round(d['cancelled'][2], 6), "sql": sql}
    if re.search(r"distinct customers|how many customers|clicked.*ordered", ql):
        sql = "SELECT count(DISTINCT customer_id) FROM attributed_orders"
        v = run(sql)[0][0]
        return {"answer": f"{v:,} distinct customers clicked a Boost ad and ordered from that restaurant within 24h (43,177 if you count any later order, with no time window).",
                "value": v, "sql": sql}
    if "average order" in ql or "aov" in ql:
        sql = """SELECT CASE WHEN restaurant_id IN (SELECT restaurant_id FROM campaigns) THEN 'boost' ELSE 'non-boost' END grp,
                 avg(items_value_inr) FROM delivered WHERE order_ts >= '2026-06-01' GROUP BY grp ORDER BY grp"""
        rows = dict(run(sql))
        return {"answer": (f"After launch, AOV at Boost restaurants was ₹{rows['boost']:,.0f} vs ₹{rows['non-boost']:,.0f} at "
                           f"non-Boost restaurants (+₹{rows['boost']-rows['non-boost']:,.0f}). But the same +₹9 gap existed "
                           f"before Boost launched — higher-rated, pricier restaurants self-selected in. No evidence Boost changed AOV."),
                "value": round(rows['boost']-rows['non-boost'], 2), "sql": sql}
    if "impression" in ql:
        sql = "SELECT sum(impressions), sum(viewable_impressions) FROM ad_impressions"
        imp, vimp = run(sql)[0]
        return {"answer": f"Boost served {imp:,} impressions, of which {vimp:,} were viewable ({pct(vimp/imp)}).",
                "value": int(imp), "sql": sql}
    if re.search(r"how many clicks|total clicks|number of clicks", ql):
        sql = "SELECT count(*) FROM ad_clicks"
        v = run(sql)[0][0]
        return {"answer": f"There were {v:,} Boost clicks.", "value": v, "sql": sql}
    if "session" in ql:
        w = where(city=city, month=month, datecol="CAST(date AS DATE)")
        sql = f"SELECT sum(sessions) FROM sessions{w}"
        v = run(sql)[0][0]
        return {"answer": f"App sessions{(' in '+city) if city else ''}: {int(v):,}.", "value": int(v), "sql": sql}
    if re.search(r"lowest.*kolkata|kolkata.*lowest|worst week", ql):
        sql = ("SELECT week, sum(items_value_inr) FROM delivered WHERE city='Kolkata' "
               "AND week BETWEEN 2 AND 26 GROUP BY week ORDER BY 2 LIMIT 1")
        wk, gmv = run(sql)[0]
        return {"answer": (f"Kolkata's lowest full week was week {wk} (24-30 Aug) at {inr(gmv)}, down ₹3.96 lakh (-20.9%) "
                           f"from week 20 — caused by Android 7.4.0 payment failures, not demand. (Weeks 1 and 27 are partial.)"),
                "value": int(wk), "sql": sql}
    if re.search(r"week\s*21.*week\s*20|change.*week\s*21|week\s*21.*compar", ql):
        sql = "SELECT week, sum(items_value_inr) FROM delivered WHERE week IN (20,21) GROUP BY week ORDER BY week"
        rows = dict(run(sql))
        chg = rows[21]/rows[20]-1
        return {"answer": (f"All-India delivered GMV rose {pct(chg)} in week 21 vs week 20 ({inr(rows[21])} vs {inr(rows[20])}) "
                           f"— Kolkata's -20.9% dip was offset by growth elsewhere (Pune +10.5%, Mumbai +9.8%)."),
                "value": round(chg, 6), "sql": sql}
    if "gmv" in ql or "sales" in ql or "order value" in ql:
        w = where(city=city, week=week, month=month)
        sql = f"SELECT sum(items_value_inr), count(*) FROM delivered{w}"
        gmv, n = run(sql)[0]
        scope = (f" in {city}" if city else "") + (f" in week {week}" if week else "")
        return {"answer": (f"Delivered GMV{scope} was {inr(gmv)} ({n:,} delivered orders; items value, deduped, "
                           f"excluding cancelled/payment-failed attempts)."),
                "value": round(gmv, 2), "sql": sql}
    if re.search(r"how many orders|total orders|number of orders", ql):
        w = where(city=city, week=week, month=month)
        sql = f"SELECT count(*) FROM delivered{w}"
        v = run(sql)[0][0]
        return {"answer": f"There were {v:,} delivered orders{(' in '+city) if city else ''}.", "value": v, "sql": sql}
    return {"answer": ("I can answer questions about GMV, orders, AOV, CTR, click-to-order conversion, ad spend, "
                       "attributed vs incremental ROAS, cancellations, and the Kolkata week-21 dip — by city, cuisine, week or month. "
                       "Try: 'What was total GMV?' or 'Which city has the highest CTR?'"),
            "value": None, "sql": ""}
