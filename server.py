"""AI-Market web app backend — run:  uvicorn server:app --reload
Then open http://localhost:8000

DATA_SOURCE=yahoo (default) uses live Yahoo Finance data.
DATA_SOURCE=demo uses generated prices (offline development only; the UI shows a DEMO banner).
"""
import math
import os
import time
import zlib
from dataclasses import asdict
from datetime import datetime

import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from tracker.data import INTERVALS, IST, normalize_symbol, nse_market_open
from tracker.signals import analyze, position_size, review_position

SOURCE = os.environ.get("DATA_SOURCE", "yahoo").lower()
WEB = os.path.join(os.path.dirname(__file__), "web")

# Search suggestions (any other NSE symbol can still be typed)
SYMBOLS = [
    "ADANIENT", "ADANIPORTS", "APOLLOHOSP", "ASIANPAINT", "AXISBANK", "BAJAJ-AUTO", "BAJAJFINSV",
    "BAJFINANCE", "BEL", "BHARTIARTL", "CIPLA", "COALINDIA", "DRREDDY", "EICHERMOT", "ETERNAL",
    "GRASIM", "HCLTECH", "HDFCBANK", "HDFCLIFE", "HINDALCO", "HINDUNILVR", "ICICIBANK", "INDIGO",
    "INFY", "ITC", "JIOFIN", "JPL", "JSWSTEEL", "KOTAKBANK", "LT", "M&M", "MARUTI", "NESTLEIND",
    "NTPC", "ONGC", "POWERGRID", "RELIANCE", "SBILIFE", "SBIN", "SHRIRAMFIN", "SUNPHARMA",
    "TATACONSUM", "TATASTEEL", "TCS", "TECHM", "TITAN", "TRENT", "ULTRACEMCO", "WIPRO",
]

app = FastAPI(title="AI-Market")
_cache: dict = {}


def _demo(symbol: str, interval: str) -> pd.DataFrame:
    """Deterministic random walk per symbol; the last candle drifts every few seconds."""
    rng = np.random.default_rng(zlib.crc32(f"{symbol}|{interval}".encode()))
    n = 300
    step = {"1m": "1min", "5m": "5min", "15m": "15min", "1h": "1h", "1d": "B"}[interval]
    idx = pd.date_range(end=pd.Timestamp.now(tz=IST).floor("min"), periods=n, freq=step)
    close = 100 * (1 + rng.uniform(0, 20)) * np.exp(np.cumsum(rng.normal(0.0003, 0.012, n)))
    close[-1] *= 1 + 0.002 * math.sin(time.time() / 7)
    spread = close * 0.008
    return pd.DataFrame({"Open": np.roll(close, 1), "High": close + spread, "Low": close - spread,
                         "Close": close, "Volume": rng.integers(1e5, 5e6, n)}, index=idx).iloc[1:]


def load(symbol: str, interval: str) -> pd.DataFrame:
    key = (symbol, interval)
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < 10:
        return hit[1]
    if SOURCE == "demo":
        df = _demo(symbol, interval)
    else:
        from tracker.data import fetch
        df = fetch(symbol, interval)
    _cache[key] = (time.time(), df)
    return df


def _t(ts, interval):
    if interval == "1d":
        return ts.strftime("%Y-%m-%d")
    ts = ts.tz_localize(IST) if ts.tzinfo is None else ts
    return int(ts.timestamp()) + 19800  # chart axis shows UTC; shift so it reads IST


def _clean(o):
    """numpy -> python, NaN -> None, so the response is valid JSON."""
    if isinstance(o, dict):
        return {k: _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (float, np.floating)):
        return None if math.isnan(o) else float(o)
    return o


def _line(df, col, interval, mask=None):
    s = df[col] if mask is None else df[col].where(mask)
    return [{"time": _t(i, interval), "value": round(float(v), 4)} for i, v in s.items() if pd.notna(v)]


def _resolve(symbol: str, exchange: str) -> str:
    return normalize_symbol(symbol, exchange) if SOURCE != "demo" else symbol.strip().upper()


def _summary(df, sig) -> dict:
    prev = float(df["Close"].iloc[-2])
    return {"price": sig.price, "change": sig.price - prev, "change_pct": (sig.price / prev - 1) * 100,
            "high": float(df["High"].iloc[-1]), "low": float(df["Low"].iloc[-1]),
            "volume": float(df["Volume"].iloc[-1])}


@app.get("/api/meta")
def meta():
    return {"source": SOURCE, "intervals": list(INTERVALS), "symbols": SYMBOLS,
            "market_open": nse_market_open(), "now": datetime.now(IST).isoformat(timespec="seconds")}


@app.get("/api/analysis/{symbol}")
def analysis(symbol: str, interval: str = "1d", exchange: str = "NSE", capital: float = 100000,
             risk: float = 1.0, buy_price: float = 0, qty: int = 0):
    if interval not in INTERVALS:
        raise HTTPException(400, f"interval must be one of {list(INTERVALS)}")
    sym = _resolve(symbol, exchange)
    try:
        df, sig = analyze(load(sym, interval))
    except Exception as e:
        raise HTTPException(404, f"{sym}: {e}")
    d = df.tail(300)
    out = {
        "symbol": sym, "interval": interval, "source": SOURCE,
        "updated": datetime.now(IST).isoformat(timespec="seconds"), "market_open": nse_market_open(),
        "quote": _summary(df, sig), "signal": asdict(sig),
        "qty": position_size(capital, risk, sig.entry, sig.stop_loss) if sig.entry else 0,
        "candles": [{"time": _t(i, interval), "open": r.Open, "high": r.High, "low": r.Low,
                     "close": r.Close, "volume": r.Volume} for i, r in d.iterrows()],
        "ind": {
            "ema20": _line(d, "EMA20", interval), "ema50": _line(d, "EMA50", interval),
            "ema200": _line(d, "EMA200", interval),
            "st_up": _line(d, "ST", interval, d["ST_DIR"] > 0), "st_dn": _line(d, "ST", interval, d["ST_DIR"] < 0),
            "rsi": _line(d, "RSI", interval), "macd": _line(d, "MACD", interval),
            "macd_sig": _line(d, "MACD_SIG", interval), "macd_hist": _line(d, "MACD_HIST", interval),
        },
        "last": {k: float(df[k].iloc[-1]) for k in ["EMA20", "EMA50", "EMA200", "RSI", "MACD", "MACD_SIG", "ATR", "ST"]},
    }
    if buy_price > 0 and qty > 0:
        out["position"] = review_position(df, sig, buy_price, qty)
    return _clean(out)


@app.get("/api/scan")
def scan(symbols: str, interval: str = "1d", exchange: str = "NSE"):
    rows = []
    for raw in [s for s in symbols.split(",") if s.strip()][:25]:
        sym = _resolve(raw, exchange)
        try:
            df, sig = analyze(load(sym, interval))
            q = _summary(df, sig)
            rows.append({"symbol": sym, "price": q["price"], "change_pct": q["change_pct"], "action": sig.action,
                         "score": sig.score, "rsi": sig.rsi, "stop_loss": sig.stop_loss,
                         "target1": sig.target1, "target2": sig.target2})
        except Exception as e:  # one bad symbol shouldn't break the scan
            rows.append({"symbol": sym, "error": str(e)})
    return _clean({"rows": rows, "updated": datetime.now(IST).isoformat(timespec="seconds")})


app.mount("/static", StaticFiles(directory=WEB), name="static")


@app.get("/")
def index():
    return FileResponse(os.path.join(WEB, "index.html"))
