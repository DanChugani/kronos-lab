"""
regimes.py — Regime tagging.

A Sharpe of 2.0 that is really "Sharpe 4 in the 2021 bull, Sharpe -1
since" is a trap. You must see performance broken out by regime, not
just the blended average. This module tags each bar as one of:

  - trend_up / trend_down : strong directional drift
  - chop                  : low directional signal, mean-reverting
  - high_vol              : elevated realized volatility (risk-off)

Tagging uses only PAST data at each point (rolling windows), so it's
safe to use inside a walk-forward loop without leaking the future.
"""

from __future__ import annotations
import numpy as np
import pandas as pd


def tag_regimes(df: pd.DataFrame, *, vol_window: int = 20,
                trend_window: int = 50, vol_quantile: float = 0.75) -> pd.Series:
    """Return a Series of regime labels aligned to df.index.
    df must contain a 'close' column."""
    close = df["close"].astype(float)
    rets = close.pct_change()

    realized_vol = rets.rolling(vol_window).std()
    vol_thresh = realized_vol.expanding(min_periods=vol_window).quantile(vol_quantile)

    sma = close.rolling(trend_window).mean()
    # normalized trend strength: distance from SMA in vol units
    trend_strength = (close - sma) / (realized_vol * close + 1e-9)

    labels = pd.Series(index=df.index, dtype="object")
    for i in range(len(df)):
        rv = realized_vol.iloc[i]
        vt = vol_thresh.iloc[i]
        ts = trend_strength.iloc[i]
        if pd.isna(rv) or pd.isna(ts):
            labels.iloc[i] = "warmup"
        elif not pd.isna(vt) and rv >= vt:
            labels.iloc[i] = "high_vol"
        elif ts > 1.0:
            labels.iloc[i] = "trend_up"
        elif ts < -1.0:
            labels.iloc[i] = "trend_down"
        else:
            labels.iloc[i] = "chop"
    return labels
