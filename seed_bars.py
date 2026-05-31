"""
seed_bars.py — pull OHLCV from yfinance into the Supabase `bars` table.

Usage:
    export SUPABASE_URL="https://hlpkyecxhpaisefsvhag.supabase.co"
    export SUPABASE_KEY="<your service-role key>"
    pip install yfinance supabase
    python seed_bars.py AAPL MSFT SPY --start 2018-01-01 --end 2024-01-01
"""
import argparse
import yfinance as yf
from engine import store


def seed(symbols, start, end, interval="1d"):
    for sym in symbols:
        print(f"downloading {sym} {start}->{end} ...", end=" ", flush=True)
        df = yf.download(sym, start=start, end=end, interval=interval,
                         auto_adjust=True, progress=False)
        if df.empty:
            print("EMPTY, skipped"); continue
        # flatten/normalize columns
        df.columns = [c[0].lower() if isinstance(c, tuple) else c.lower()
                      for c in df.columns]
        df = df[["open", "high", "low", "close", "volume"]]
        n = store.upsert_bars(df, sym, interval=interval)
        print(f"upserted {n} bars")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("symbols", nargs="+")
    ap.add_argument("--start", default="2018-01-01")
    ap.add_argument("--end", default="2024-01-01")
    ap.add_argument("--interval", default="1d")
    a = ap.parse_args()
    seed(a.symbols, a.start, a.end, a.interval)
