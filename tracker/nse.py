"""Load NSE connector (bhavcopy / live quote) data into the OHLCV frame the signal engine uses.

Accepts:
  * JSON from get_stock_history: a single response, a list of responses (chunks),
    or a plain list of daily records ({date, open, high, low, close, volume, series})
  * CSV with columns date,open,high,low,close,volume
"""
import json
from pathlib import Path

import pandas as pd

COLS = {"open": "Open", "high": "High", "low": "Low", "close": "Close", "volume": "Volume"}


def _records(obj) -> list:
    if isinstance(obj, dict):
        return obj.get("data", [obj])
    out = []
    for item in obj:
        out.extend(_records(item) if isinstance(item, dict) and "data" in item else [item])
    return out


def from_records(records: list) -> pd.DataFrame:
    df = pd.DataFrame(records)
    if "series" in df:  # skip T0 / odd-lot rows, keep regular equity series
        df = df[df["series"].isin(["EQ", "BE", "SM"])]
    df["date"] = pd.to_datetime(df["date"])
    df = df.drop_duplicates("date", keep="last").sort_values("date").set_index("date")
    return df[list(COLS)].rename(columns=COLS).astype(float)


def load_file(path: str) -> pd.DataFrame:
    p = Path(path)
    if p.suffix.lower() == ".csv":
        return from_records(pd.read_csv(p).to_dict("records"))
    return from_records(_records(json.loads(p.read_text())))


def apply_live_quote(df: pd.DataFrame, quote: dict) -> pd.DataFrame:
    """Merge a cm_get_stock_quote 'stock' payload as today's candle (live LTP)."""
    q = quote.get("stock", quote)
    day = pd.Timestamp(str(q["latestTimestamp"])[:10])
    df = df.copy()
    df.loc[day, ["Open", "High", "Low", "Close", "Volume"]] = [
        q["openPrice"], q["highPrice"], q["lowPrice"], q["lastTradedPrice"], q["volume"]]
    return df.sort_index()
