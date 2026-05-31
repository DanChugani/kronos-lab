"""
store.py — Supabase-backed data access (REST client).

Replaces CSV loading. Three layers, matching the DB schema:
  bars       — OHLCV market data
  forecasts  — cached Kronos output (keyed on every input that
               affects the result, so identical requests are cache hits)
  runs / run_results — logged backtests for comparison + honest trial counts

Auth: use the SERVICE-ROLE key from a server-side process you control.
Set SUPABASE_URL and SUPABASE_KEY in the environment. Never ship the
service-role key to a browser or public client.
"""

from __future__ import annotations
import os
import pandas as pd
from supabase import create_client, Client


def _client() -> Client:
    url = os.environ["SUPABASE_URL"]
    key = os.environ["SUPABASE_KEY"]   # service-role key, server-side only
    return create_client(url, key)


sb = _client()


# ---------- Layer 1: bars ----------
def load_bars(symbol: str, interval: str = "1d",
              start: str | None = None, end: str | None = None) -> pd.DataFrame:
    q = (sb.table("bars").select("ts,open,high,low,close,volume")
         .eq("symbol", symbol).eq("interval", interval).order("ts"))
    if start:
        q = q.gte("ts", start)
    if end:
        q = q.lte("ts", end)
    rows = q.execute().data
    if not rows:
        raise ValueError(f"no bars for {symbol} {interval} — seed the DB first")
    df = pd.DataFrame(rows)
    df["ts"] = pd.to_datetime(df["ts"])
    return df.set_index("ts").sort_index()


def upsert_bars(df: pd.DataFrame, symbol: str, interval: str = "1d",
                source: str = "yfinance", chunk: int = 500):
    """Idempotent insert. The (symbol, ts, interval) unique constraint
    means re-running never duplicates."""
    recs = []
    for ts, r in df.iterrows():
        recs.append({
            "symbol": symbol, "ts": pd.Timestamp(ts).isoformat(),
            "open": float(r["open"]), "high": float(r["high"]),
            "low": float(r["low"]), "close": float(r["close"]),
            "volume": float(r.get("volume", 0) or 0),
            "interval": interval, "source": source,
        })
    for i in range(0, len(recs), chunk):
        sb.table("bars").upsert(recs[i:i + chunk],
                                on_conflict="symbol,ts,interval").execute()
    return len(recs)


# ---------- Layer 2: forecast cache ----------
def get_cached_forecast(key: dict) -> dict | None:
    q = sb.table("forecasts").select("*")
    for k, v in key.items():
        q = q.eq(k, v)
    r = q.limit(1).execute().data
    return r[0] if r else None


def save_forecast(row: dict):
    sb.table("forecasts").upsert(
        row,
        on_conflict=("symbol,interval,decision_ts,model_name,"
                     "lookback,pred_len,sample_count,temperature,top_p")
    ).execute()


# ---------- Layer 3: runs + results ----------
def save_run(run_row: dict, result_row: dict) -> str:
    rid = sb.table("runs").insert(run_row).execute().data[0]["id"]
    result_row = {**result_row, "run_id": rid}
    sb.table("run_results").insert(result_row).execute()
    return rid


def trials_for(symbol: str) -> int:
    """How many configs you've actually run on this symbol — the honest
    n_trials for the deflated Sharpe. The DB stops you fooling yourself."""
    r = sb.table("trial_counts").select("n_trials").eq("symbol", symbol).execute().data
    return int(r[0]["n_trials"]) if r else 0
