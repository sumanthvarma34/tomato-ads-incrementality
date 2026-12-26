"""Tomato Ads live link: dashboard + AI analyst.

Endpoints:
  GET  /            dashboard (KPIs, charts, findings, ask box, 15 answers)
  POST /api/ask     {"question": "..."} -> {"answer", "value", "sql"}  (test hook)
  GET  /healthz     liveness
Run: uvicorn app.main:app --host 0.0.0.0 --port $PORT
"""
import json, pathlib
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse
from app.analyst import answer

ROOT = pathlib.Path(__file__).resolve().parent.parent
app = FastAPI(title="Tomato Ads — is Boost incremental?")

@app.get("/healthz")
def healthz():
    return {"ok": True}

@app.post("/api/ask")
async def ask(request: Request):
    try:
        body = await request.json()
    except Exception:
        body = {}
    question = body.get("question", "") if isinstance(body, dict) else ""
    try:
        return JSONResponse(answer(str(question)))
    except Exception as e:  # never 500 on the test hook
        return JSONResponse({"answer": f"I couldn't answer that ({type(e).__name__}). "
                                       "Try asking about GMV, CTR, conversion, spend or ROAS.",
                             "value": None, "sql": ""})

@app.get("/chart/{name}")
def chart(name: str):
    p = ROOT / "report" / name
    if p.exists() and p.suffix == ".png":
        return FileResponse(p)
    return JSONResponse({"error": "not found"}, status_code=404)

@app.get("/", response_class=HTMLResponse)
def dashboard():
    return (ROOT / "app" / "dashboard.html").read_text()
