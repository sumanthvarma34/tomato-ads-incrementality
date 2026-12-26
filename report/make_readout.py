"""2-page executive readout PDF (incl. CFO memo). Run: python report/make_readout.py"""
import pathlib
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.colors import HexColor
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image, Table, TableStyle, HRFlowable
ROOT = pathlib.Path(__file__).resolve().parent.parent
RED = HexColor("#c0392b"); GREY = HexColor("#555555")
S = {
 "title": ParagraphStyle("t", fontName="Helvetica-Bold", fontSize=17, leading=20, textColor=RED),
 "sub": ParagraphStyle("s", fontName="Helvetica", fontSize=9, leading=11, textColor=GREY),
 "h": ParagraphStyle("h", fontName="Helvetica-Bold", fontSize=11, leading=13, spaceBefore=8, spaceAfter=3),
 "b": ParagraphStyle("b", fontName="Helvetica", fontSize=9.5, leading=13, spaceAfter=4),
 "small": ParagraphStyle("sm", fontName="Helvetica", fontSize=8.5, leading=11, textColor=GREY),
}
story = []
story.append(Paragraph("Tomato Ads: is Boost actually incremental?", S["title"]))
story.append(Paragraph("Executive readout · India AI Open Round 2, Data Analyst (Gen AI) Scale · "
                       "6 Apr–4 Oct 2026 · 9 cities · ~1.6M rows · Sumanth Raghu Varma Chakrala", S["sub"]))
story.append(Spacer(1, 4))
story.append(Paragraph("<b>Verdict: Boost mostly redistributes orders between restaurants; it barely grows the market. "
  "Sales' 3x ROAS is attribution, not incrementality — the causal estimate is ~0.5x.</b>", S["b"]))
kpi = Table([
 ["Delivered GMV", "Ad spend", "Attributed ROAS", "Incremental ROAS", "CTR", "Click→order"],
 ["₹44.02 cr", "₹77.74 lakh", "3.12x", "~0.48x", "2.29% / 3.52%*", "5.24%"]],
 colWidths=[28*mm]*6)
kpi.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),RED),("TEXTCOLOR",(0,0),(-1,0),HexColor("#ffffff")),
 ("FONTNAME",(0,0),(-1,-1),"Helvetica-Bold"),("FONTSIZE",(0,0),(-1,-1),8.5),
 ("ALIGN",(0,0),(-1,-1),"CENTER"),("BOX",(0,0),(-1,-1),0.5,GREY),("INNERGRID",(0,0),(-1,-1),0.25,GREY),
 ("TOPPADDING",(0,0),(-1,-1),4),("BOTTOMPADDING",(0,0),(-1,-1),4)]))
story.append(kpi)
story.append(Paragraph("* served / viewable impressions. GMV = delivered items value, deduped orders.", S["small"]))
story.append(Paragraph("How we know: the staggered rollout is a natural experiment", S["h"]))
story.append(Paragraph(
 "Boost launched 1 Jun in Bengaluru, Hyderabad, Pune and Chennai, and 27 Jul in the other five cities. "
 "Comparing early vs still-untreated late cities (difference-in-differences, pre 6 Apr–31 May vs post 1 Jun–26 Jul), "
 "city GMV rose only <b>+1.4%</b> and orders <b>+1.7%</b> — about <b>₹9.2 lakh</b> incremental GMV against "
 "<b>₹19.1 lakh</b> spend in that window, i.e. <b>incremental ROAS ≈ 0.48x</b>. The late wave shows a similar "
 "+2.3% when it switches on. Inside early cities, Boost restaurants grew ~7% relative to non-Boost restaurants and "
 "their share of city GMV rose 38.9% → 41.1%, while non-Boost GMV was flat: <b>share shift, not market growth</b>. "
 "Average order value did not move (₹579 vs ₹570 after launch, but the same +₹9 gap existed before launch — "
 "higher-rated restaurants, 4.20 vs 3.86 stars, self-selected into Boost). Caveats: only 9 cities, campaigns ramped "
 "over ~3 weeks after each launch (diluting the estimate), and a pre-period placebo is +0.6%, so treat 0.48x as "
 "“well under 1x”, not a precise constant.", S["b"]))
story.append(Image(str(ROOT/"report/chart_roas.png"), width=62*mm, height=47*mm))
story.append(Paragraph("Why sales sees 3x", S["h"]))
story.append(Paragraph(
 "Attributing every delivered order to a Boost click by the same customer at the same restaurant in the prior 24h "
 "gives ₹2.43 crore attributed GMV ÷ ₹77.74 lakh spend = <b>3.12x</b> — exactly sales' claim. But most of those "
 "orders would have happened anyway: the experiment says only about one-sixth of attributed GMV is truly created. "
 "Restaurants are therefore paying ~₹9.66 per click largely to defend share against each other — individually "
 "rational, collectively a tax. 94 of 411 campaigns even run on a “visibility” objective (₹16.5 lakh spend) that "
 "cannot be judged on orders at all.", S["b"]))
story.append(Paragraph("Kolkata week 21: an app bug, not demand", S["h"]))
story.append(Paragraph(
 "Kolkata delivered GMV fell <b>20.9%</b> in week 21 (24–30 Aug, ₹14.99 lakh vs ₹18.95 lakh), its lowest full week. "
 "Order attempts and sessions were stable; Android <b>7.4.0</b>, rolled out in Kolkata that week, delivered only "
 "<b>51.7%</b> of its orders as payment failures jumped 53 → 648, versus ~95% delivered on every other version. "
 "The 7.4.1 hotfix restored 93.6%. Heavy rain (241mm) coincided but cannot explain a payment-failure spike. "
 "All-India GMV still rose +0.67% that week. Estimated lost GMV in Kolkata that week: ~₹3.8–4.0 lakh.", S["b"]))
story.append(Image(str(ROOT/"report/chart_kolkata.png"), width=120*mm, height=55*mm))
story.append(Paragraph("CFO memo", S["h"]))
story.append(Paragraph(
 "<b>To:</b> CFO, Tomato · <b>From:</b> Ads analytics · <b>Re:</b> Boost pricing and claims<br/>"
 "1) <b>Stop selling 3x.</b> The defensible number is incremental ROAS ≈ 0.5x at current CPCs (~₹9.66/click). "
 "Continuing the 3x claim risks churn and refunds when restaurants run their own holdouts.<br/>"
 "2) <b>Reprice or restructure.</b> At ~0.5x incremental GMV per rupee, and restaurant margins well under 100%, "
 "the average advertiser loses money on truly incremental orders; they pay to defend share. Either cut CPCs, "
 "move to pay-per-incremental-order, or cap auction intensity so share defence gets cheaper.<br/>"
 "3) <b>Fix measurement.</b> Mandate geo-holdouts on every launch, report attributed and incremental ROAS side by "
 "side, and settle the metric spec (delivered GMV, viewable impressions, 24h window) — see METRIC_DECISIONS.md.<br/>"
 "4) <b>Fix release safety.</b> The Kolkata 7.4.0 payment bug cost ~₹4 lakh GMV in one city-week and was invisible "
 "in sessions. Gate rollouts on payment-success rate by app version, with automatic rollback.<br/>"
 "5) <b>Budget hygiene.</b> 1,408 campaign-days exceeded daily budgets (up to 1.81x) and 36 clicks pre-date city "
 "launch — billing controls need an audit before scale-up.", S["b"]))
story.append(Paragraph("Recommendations for the ads team (daily use)", S["h"]))
story.append(Paragraph(
 "Use the live AI analyst for daily questions (every answer shows its SQL); judge campaigns on incremental, not "
 "attributed, ROAS; prioritise Pizza/Street Food-style high-conversion segments (5.96%/5.74% click→order) and "
 "Ahmedabad-style high-CTR inventory (3.33%); and treat “visibility” campaigns as brand spend with separate KPIs. "
 "Data quality: 1,200 duplicate order rows removed, 369 city-alias rows normalised, 400 orders missing customer_id.", S["b"]))
story.append(HRFlowable())
story.append(Paragraph("Reproducibility: repo contains cleaned parquet, SQL views, analysis scripts and the analyst app. "
 "AI tools assisted the build; all numbers were verified by running the SQL (see AI_USE_LOG.md).", S["small"]))
doc = SimpleDocTemplate(str(ROOT/"report/executive_readout.pdf"), pagesize=A4,
                        leftMargin=16*mm, rightMargin=16*mm, topMargin=14*mm, bottomMargin=14*mm,
                        title="Tomato Ads — executive readout", author="Sumanth Raghu Varma Chakrala")
doc.build(story)
print("written", ROOT/"report/executive_readout.pdf")
