"""
backtest.py — The cost-aware, look-ahead-free backtest engine.

Design rules a desk would insist on, enforced in code:

  1. NEXT-BAR FILLS. The decision is made on bar t's close; the fill
     happens at bar t+1's open. You can never trade on information you
     didn't have. This alone removes the #1 retail backtest lie.
  2. EVERY fill is charged the full cost model (spread+impact+fees).
  3. Risk controls override the signal, every bar.
  4. WALK-FORWARD ready: the signal function only ever sees data up to
     the current bar. No peeking.

The engine is signal-agnostic. Kronos plugs in as a `signal_fn` that
returns (expected_return, pred_vol_bar, up_prob) given the lookback
window. A momentum baseline is provided so you always have something
to beat.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Callable
import numpy as np
import pandas as pd

from .costs import CostModel
from .sizing import SizingConfig
from .risk import RiskManager, RiskConfig
from .regimes import tag_regimes
from . import metrics


# A signal function takes a lookback DataFrame (ending at the decision bar)
# and returns: expected_return (decimal), pred_vol_bar (decimal), up_prob (0..1)
SignalFn = Callable[[pd.DataFrame], "tuple[float, float, float]"]


@dataclass
class BacktestConfig:
    lookback: int = 60
    initial_equity: float = 100_000.0
    bars_per_year: float = 252.0
    n_trials_assumed: int = 1     # for deflated Sharpe honesty
    cost: CostModel = field(default_factory=CostModel)
    sizing: SizingConfig = field(default_factory=SizingConfig)
    risk: RiskConfig = field(default_factory=RiskConfig)


def momentum_signal(window: pd.DataFrame) -> tuple[float, float, float]:
    """Baseline: simple trailing-return momentum with vol estimate.
    Replace this with a Kronos-backed function to test the model."""
    close = window["close"].astype(float)
    rets = close.pct_change().dropna()
    if len(rets) < 5:
        return 0.0, 0.01, 0.5
    mom = close.iloc[-1] / close.iloc[-min(20, len(close))] - 1
    vol = float(rets.std())
    exp_ret = np.tanh(mom) * vol * 3          # crude expected next-bar return
    up_prob = 0.5 + np.tanh(mom) * 0.2        # crude confidence
    return float(exp_ret), vol, float(np.clip(up_prob, 0.05, 0.95))


def run_backtest(df: pd.DataFrame, signal_fn: SignalFn = momentum_signal,
                 cfg: BacktestConfig | None = None) -> dict:
    """df needs columns: open, high, low, close, volume (datetime index).
    Returns a dict with per-bar series and a metrics report."""
    cfg = cfg or BacktestConfig()
    df = df.copy()
    df.index = pd.to_datetime(df.index)
    regimes = tag_regimes(df)

    rm = RiskManager(cfg.risk)
    equity = cfg.initial_equity
    position = 0.0          # signed fraction of equity currently held
    shares = 0.0
    entry_price = 0.0
    side = 0

    records = []
    trade_returns = []
    n = len(df)

    for t in range(cfg.lookback, n - 1):  # -1 so a t+1 fill bar always exists
        row = df.iloc[t]
        next_open = float(df.iloc[t + 1]["open"])
        day_key = df.index[t].strftime("%Y-%m-%d")

        if rm.state.day_key != day_key:
            rm.new_day(day_key, equity)

        # mark-to-market on this bar's close
        bar_ret = float(df.iloc[t]["close"] / df.iloc[t - 1]["close"] - 1)
        equity *= (1 + position * bar_ret)

        # --- risk overrides (checked before any new signal) ---
        forced_flat = False
        reason = ""
        if rm.check_data_anomaly(bar_ret):
            forced_flat, reason = True, "data_anomaly"
        elif rm.check_drawdown(equity):
            forced_flat, reason = True, "daily_drawdown"
        elif position != 0:
            stop = rm.apply_stops(entry_price, float(row["close"]), side)
            if stop:
                forced_flat, reason = True, stop

        # --- decide target position ---
        if forced_flat or rm.state.halted_today:
            target = 0.0
        else:
            window = df.iloc[t - cfg.lookback + 1: t + 1]
            exp_ret, pred_vol, up_prob = signal_fn(window)
            # round-trip cost estimate in bps for the cost gate
            notional = abs(equity * cfg.sizing.max_position_pct)
            dvol = float(row["close"]) * float(row.get("volume", 0) or 0)
            rt_cost_bps = 2 * (cfg.cost.half_spread_bps
                               + cfg.cost.slippage_bps(notional, dvol))
            target = cfg.sizing.size(
                expected_return=exp_ret, pred_vol_bar=pred_vol,
                round_trip_cost_bps=rt_cost_bps, up_prob=up_prob)
            target = rm.cap_exposure(target, 0.0)

        # --- execute change at NEXT bar open, charging costs ---
        delta = target - position
        cost_dollars = 0.0
        if abs(delta) > 1e-6:
            trade_side = 1 if delta > 0 else -1
            trade_shares = abs(delta) * equity / next_open
            dvol_next = next_open * float(df.iloc[t + 1].get("volume", 0) or 0)
            cb = cfg.cost.total_cost(trade_shares, next_open, trade_side, dvol_next)
            cost_dollars = cb["total_cost"]
            equity -= cost_dollars  # costs paid from equity

            # record a completed trade's return when flipping/closing
            if position != 0 and (np.sign(target) != np.sign(position) or target == 0):
                tr = side * (next_open - entry_price) / entry_price
                trade_returns.append(tr)

            if target != 0:
                entry_price = cb["effective_price"]
                side = 1 if target > 0 else -1
            else:
                side = 0
            position = target

        records.append({
            "timestamp": df.index[t],
            "close": float(row["close"]),
            "equity": equity,
            "position": position,
            "regime": regimes.iloc[t],
            "cost_dollars": cost_dollars,
            "forced_flat_reason": reason,
        })

    res = pd.DataFrame(records).set_index("timestamp")
    res["returns"] = res["equity"].pct_change()

    # buy & hold benchmark over the same span
    span = df.loc[res.index[0]:res.index[-1]]
    bh_equity = cfg.initial_equity * (span["close"] / span["close"].iloc[0])

    report = metrics.full_report(
        res["returns"], res["equity"], res["position"],
        pd.Series(trade_returns), n_trials=cfg.n_trials_assumed,
        bars_per_year=cfg.bars_per_year)
    report["buy_hold_return"] = float(bh_equity.iloc[-1] / bh_equity.iloc[0] - 1)
    report["total_costs_paid"] = float(res["cost_dollars"].sum())
    report["beat_buy_hold"] = report["total_return"] > report["buy_hold_return"]

    # per-regime breakdown — the anti-overfitting lens
    regime_perf = {}
    for reg, grp in res.groupby("regime"):
        if reg == "warmup" or len(grp) < 5:
            continue
        regime_perf[reg] = {
            "bars": int(len(grp)),
            "sharpe": metrics.sharpe(grp["returns"], cfg.bars_per_year),
            "mean_return_bp": float(grp["returns"].mean() * 1e4),
        }
    report["regime_performance"] = regime_perf

    return {
        "result": res,
        "buy_hold_equity": bh_equity,
        "report": report,
        "risk_notes": rm.state.notes,
        "trade_returns": trade_returns,
    }


def walk_forward(df: pd.DataFrame, signal_fn: SignalFn = momentum_signal,
                 cfg: BacktestConfig | None = None,
                 train_bars: int = 252, test_bars: int = 63) -> dict:
    """Roll through the data in train/test blocks, only ever evaluating
    out-of-sample. Concatenate the OOS segments into one honest curve.
    (signal_fn is assumed pre-fit or self-contained; the harness
    guarantees the EVALUATION is walk-forward even if the model isn't
    re-fit each block.)"""
    cfg = cfg or BacktestConfig()
    segments, start = [], train_bars
    while start + test_bars < len(df):
        block = df.iloc[start - cfg.lookback: start + test_bars]
        out = run_backtest(block, signal_fn, cfg)
        segments.append(out["result"])
        start += test_bars
    if not segments:
        return run_backtest(df, signal_fn, cfg)
    combined = pd.concat(segments)
    combined = combined[~combined.index.duplicated(keep="first")]
    combined["returns"] = combined["equity"].pct_change()
    report = metrics.full_report(
        combined["returns"], combined["equity"], combined["position"],
        pd.Series(out["trade_returns"]), n_trials=cfg.n_trials_assumed,
        bars_per_year=cfg.bars_per_year)
    return {"result": combined, "report": report, "n_segments": len(segments)}
