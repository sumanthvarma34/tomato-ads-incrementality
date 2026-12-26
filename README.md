# Tomato Ads — is restaurant advertising actually incremental?

India AI Open 2026, Round 2 · Data Analyst (Gen AI), Scale · Sumanth Raghu Varma Chakrala

**Verdict: Boost mostly redistributes orders between restaurants; it barely grows the market.
Sales' 3x ROAS is attribution (3.12x at a 24h last-click window). The causal estimate from the
staggered rollout is incremental ROAS ≈ 0.48x.** Kolkata's week-21 GMV dip (−20.9%) was an
Android 7.4.0 payment bug, not demand or rain.

## What's here
- `app/` — FastAPI live link: dashboard at `/`, AI analyst at `POST /api/ask`
  (`{"question": "..."}` → `{"answer", "value", "sql"}`; refuses data-changing requests,
  asks back when a question is ambiguous). Deterministic intent parser → audited SQL templates
  → DuckDB, so every answer shows the exact SQL that ran.
- `sql/00_clean_views.sql` — clean layer (dedupe, city aliases, GMV/week/attribution definitions).
- `analysis/answers.py` — the 15 business questions in SQL → `analysis/results.json`.
- `analysis/incrementality.py` — staggered-rollout difference-in-differences + Kolkata diagnosis + charts.
- `report/executive_readout.pdf` — 2-page executive readout incl. CFO memo (`report/make_readout.py`).
- `data_clean/` — cleaned parquet of the provided dataset (orders deduped by order_id).
- `METRIC_DECISIONS.md`, `ANSWERS.md`, `AI_USE_LOG.md`.

## Run locally
```bash
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000
# open http://localhost:8000
curl -X POST localhost:8000/api/ask -H 'Content-Type: application/json' \
  -d '{"question":"What is the incremental ROAS?"}'
```
Deploy: `render.yaml` (Render free web service) or the included `Dockerfile`
(e.g. Hugging Face Spaces). Keep the live link up until 31 Jan 2027.

## Headline numbers
Delivered GMV ₹44.02 crore · spend ₹77.74 lakh · 411/1,080 restaurants ran Boost ·
CTR 2.29% served / 3.52% viewable · 5.24% of clicks → order in 24h ·
attributed ROAS 3.12x vs incremental ~0.48x · city GMV +1.4%, orders +1.7% (DiD).
