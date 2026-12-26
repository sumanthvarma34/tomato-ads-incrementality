# Metric decisions (the spec was ambiguous on purpose — here is what I chose and why)

| Metric | Decision | Why / sensitivity |
|---|---|---|
| GMV | `items_value_inr` on **delivered** orders only | Cancelled/payment-failed attempts are not revenue. All-status GMV would be ₹46.60 cr vs ₹44.02 cr delivered. Delivery fee excluded (pass-through), discount not deducted (promo cost, reported separately). |
| Duplicate orders | Removed 1,200 duplicate `order_id` rows (keep first) | Raw export double-counts them; 5 ids even appear with different city spellings / missing customer. |
| City | Restaurant's city is system of record; aliases Bangalore/Bombay/Calcutta/New Delhi (369 rows) normalised | Order-level city strings are dirty; restaurant dimension is clean (120/city). |
| Week | Mon–Sun calendar week; week 1 = 6–12 Apr 2026 | Dataset starts Mon 6 Apr and ends Sun 4 Oct (week 27 is 1 day, partial — excluded from "lowest week"). This makes week 21 = 24–30 Aug, the Kolkata dip week. |
| CTR | Headline on **served** impressions (2.29%), viewable alongside (3.52%) | Spec says clicks/impressions; viewable is the fairer denominator (only 65% viewable). Reporting both avoids hiding the choice. |
| Attributed order | Last Boost click by same customer at same restaurant within **24h** before a delivered order | Reproduces sales' claimed 3x almost exactly (3.12x), which identifies their definition. 1h window → 0.13x; 7d → 3.79x: window choice drives the claim. |
| Conversion rate | Converting clicks ÷ all clicks (5.24%) | Click-level, matching "share of clicks that led to an order". |
| ROAS (sales) | Attributed delivered GMV ÷ spend = 3.12x | See attribution above. Includes visibility-objective spend in denominator. |
| Incremental ROAS | City-level DiD incremental GMV ÷ spend in treated window ≈ 0.48x | Staggered rollout is the only exogenous variation; restaurant-level comparisons are contaminated by self-selection (Boost restaurants rated 4.20 vs 3.86). |
| Active campaign / ran Boost | Has a campaign row (411 restaurants, 1 campaign each) | 94 campaigns are "visibility" objective — flagged wherever spend is judged on orders. |
| AOV | Delivered items value per delivered order | Compared pre/post to expose selection (gap existed before launch). |

Data-quality flags found: 400 orders missing customer_id; 36 clicks before their city's launch;
1,408 campaign-days over daily budget (max 1.81x); click cost never exceeds bid;
sessions stable during Kolkata week 21 while payment failures spiked (app bug signature).
