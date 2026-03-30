"""FastAPI app: REST API + static dashboard."""

from __future__ import annotations

from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from web.schemas import AnalyzeRequest, DefaultsResponse
from web.service import analyze_watchlist, default_seed_symbols

load_dotenv()

STATIC = Path(__file__).resolve().parent / "static"

app = FastAPI(
    title="ETF Momentum Alert API",
    description="Analyzes tickers using the etf_momentum package (yfinance). Not financial advice.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:8000",
        "http://localhost:8000",
        "http://127.0.0.1:5173",
        "http://localhost:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/defaults", response_model=DefaultsResponse)
def api_defaults() -> DefaultsResponse:
    """Recommended first-load watchlist (same as CLI default universe)."""
    return DefaultsResponse(symbols=default_seed_symbols())


@app.get("/api/symbols")
def api_symbols() -> dict:
    """Placeholder: watchlist is client-side (localStorage)."""
    return {
        "note": "Watchlist is stored in the browser. Use POST /api/analyze with body symbols.",
        "recommended": default_seed_symbols(),
    }


@app.post("/api/analyze")
def api_analyze(body: AnalyzeRequest) -> dict:
    return analyze_watchlist(body.symbols)


app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
