"""
metrics.py — Honest performance attribution.

A cumulative-return curve flatters everything. A desk wants the full
panel, and crucially the metrics that punish overfitting:

  - Sharpe / Sortino (annualized)
  - Max drawdown + recovery time
  - Turnover (proxy for cost sensitivity)
  - Hit rate and win/loss asymmetry
  - DEFLATED Sharpe Ratio: if you tried N configs and kept the best,
    your reported Sharpe is inflated by selection. DSR discounts it.
"""

from __future__ import annotations
import numpy as np
import pandas as pd
from scipy import stats


def _ann_factor(bars_per_year: float) -> float:
    return np.sqrt(bars_per_year)


def sharpe(returns: pd.Series, bars_per_year: float = 252) -> float:
    r = returns.dropna()
    if r.std() == 0 or len(r) < 2:
        return 0.0
    return float(r.mean() / r.std() * _ann_factor(bars_per_year))


def sortino(returns: pd.Series, bars_per_year: float = 252) -> float:
    r = returns.dropna()
    downside = r[r < 0]
    if len(downside) < 2 or downside.std() == 0:
        return 0.0
    return float(r.mean() / downside.std() * _ann_factor(bars_per_year))


def max_drawdown(equity: pd.Series) -> dict:
    eq = equity.dropna()
    if len(eq) < 2:
        return {"max_drawdown": 0.0, "recovery_bars": 0}
    running_max = eq.cummax()
    dd = (eq - running_max) / running_max
    trough = dd.idxmin()
    max_dd = float(dd.min())
    # recovery: bars from trough until equity reclaims the prior peak
    peak_val = running_max.loc[trough]
    after = eq.loc[trough:]
    recovered = after[after >= peak_val]
    rec_bars = int(eq.index.get_indexer([recovered.index[0]])[0]
                   - eq.index.get_indexer([trough])[0]) if len(recovered) else -1
    return {"max_drawdown": max_dd, "recovery_bars": rec_bars}


def turnover(weights: pd.Series) -> float:
    """Average absolute change in position per bar."""
    return float(weights.diff().abs().mean())


def hit_stats(trade_returns: pd.Series) -> dict:
    t = trade_returns.dropna()
    if len(t) == 0:
        return {"hit_rate": 0.0, "avg_win": 0.0, "avg_loss": 0.0, "win_loss_ratio": 0.0}
    wins, losses = t[t > 0], t[t < 0]
    avg_win = float(wins.mean()) if len(wins) else 0.0
    avg_loss = float(losses.mean()) if len(losses) else 0.0
    return {
        "hit_rate": float(len(wins) / len(t)),
        "avg_win": avg_win,
        "avg_loss": avg_loss,
        "win_loss_ratio": abs(avg_win / avg_loss) if avg_loss else 0.0,
    }


def deflated_sharpe(returns: pd.Series, n_trials: int, bars_per_year: float = 252) -> float:
    """Probability the true Sharpe > 0 after accounting for selection
    across n_trials configurations and the return distribution's
    skew/kurtosis. Bailey & Lopez de Prado. Returns a probability 0..1.
    A backtest Sharpe means little if DSR is near 0.5 or below."""
    r = returns.dropna()
    if len(r) < 10 or r.std() == 0:
        return 0.0
    sr = r.mean() / r.std()                    # per-bar Sharpe
    T = len(r)
    skew = float(stats.skew(r))
    kurt = float(stats.kurtosis(r, fisher=False))

    # expected max Sharpe from n_trials of pure noise (selection bias)
    if n_trials < 1:
        n_trials = 1
    emc = 0.5772156649  # Euler-Mascheroni
    z = stats.norm.ppf
    expected_max = (
        (1 - emc) * z(1 - 1.0 / n_trials)
        + emc * z(1 - 1.0 / (n_trials * np.e))
    ) if n_trials > 1 else 0.0
    sr0 = expected_max / np.sqrt(T)  # benchmark Sharpe from selection alone

    # deflated Sharpe statistic
    denom = np.sqrt(1 - skew * sr + (kurt - 1) / 4 * sr ** 2)
    if denom <= 0:
        return 0.0
    dsr = stats.norm.cdf((sr - sr0) * np.sqrt(T - 1) / denom)
    return float(dsr)


def full_report(returns: pd.Series, equity: pd.Series, weights: pd.Series,
                trade_returns: pd.Series, n_trials: int = 1,
                bars_per_year: float = 252) -> dict:
    rep = {
        "total_return": float(equity.iloc[-1] / equity.iloc[0] - 1) if len(equity) > 1 else 0.0,
        "sharpe": sharpe(returns, bars_per_year),
        "sortino": sortino(returns, bars_per_year),
        "turnover": turnover(weights),
        "deflated_sharpe": deflated_sharpe(returns, n_trials, bars_per_year),
        "n_trials_assumed": n_trials,
    }
    rep.update(max_drawdown(equity))
    rep.update(hit_stats(trade_returns))
    return rep
