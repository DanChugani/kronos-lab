"""
demo.py — Prove the engine works and show costs biting.

Generates a synthetic US-equity-like daily series with regimes baked
in (trend, chop, vol spike), then runs the momentum baseline:
  (a) with a zero-cost model  -> the flattering 'retail' backtest
  (b) with the realistic cost model -> the honest one
The gap between them is the alpha that doesn't actually exist.
"""

import numpy as np
import pandas as pd
from engine.backtest import run_backtest, BacktestConfig, momentum_signal
from engine.costs import CostModel
import json

np.random.seed(7)

def synth(n=900, start_price=100.0):
    """Daily bars with three regimes stitched together."""
    rets = []
    # regime 1: gentle uptrend
    rets += list(np.random.normal(0.0006, 0.010, 300))
    # regime 2: choppy / mean-reverting
    base = np.random.normal(0, 0.012, 300)
    rets += list(base - 0.3 * np.r_[0, base[:-1]])
    # regime 3: high-vol drawdown then recovery
    rets += list(np.random.normal(-0.0004, 0.025, 300))
    rets = np.array(rets)
    close = start_price * np.cumprod(1 + rets)
    high = close * (1 + np.abs(np.random.normal(0, 0.004, len(close))))
    low = close * (1 - np.abs(np.random.normal(0, 0.004, len(close))))
    open_ = np.r_[start_price, close[:-1]] * (1 + np.random.normal(0, 0.002, len(close)))
    vol = np.random.lognormal(15, 0.4, len(close))  # dollar-ish volume proxy
    idx = pd.date_range("2021-01-01", periods=len(close), freq="B")
    return pd.DataFrame({"open": open_, "high": high, "low": low,
                         "close": close, "volume": vol}, index=idx)

df = synth()

# (a) zero cost
free = BacktestConfig(cost=CostModel(half_spread_bps=0, commission_per_share=0,
                                     min_commission=0, impact_coef=0,
                                     sec_fee_rate=0, taf_per_share=0))
out_free = run_backtest(df, momentum_signal, free)

# (b) realistic cost
real = BacktestConfig(cost=CostModel())  # defaults: 2bp spread, impact, fees
out_real = run_backtest(df, momentum_signal, real)

def show(tag, out):
    r = out["report"]
    print(f"\n=== {tag} ===")
    print(f"  total return     : {r['total_return']:+.2%}")
    print(f"  buy & hold       : {r['buy_hold_return']:+.2%}")
    print(f"  beat buy&hold    : {r['beat_buy_hold']}")
    print(f"  Sharpe           : {r['sharpe']:.2f}")
    print(f"  Sortino          : {r['sortino']:.2f}")
    print(f"  max drawdown     : {r['max_drawdown']:.2%}")
    print(f"  hit rate         : {r['hit_rate']:.2%}")
    print(f"  win/loss ratio   : {r['win_loss_ratio']:.2f}")
    print(f"  turnover         : {r['turnover']:.4f}")
    print(f"  deflated Sharpe  : {r['deflated_sharpe']:.3f}  (prob true Sharpe>0)")
    print(f"  total costs paid : ${r['total_costs_paid']:,.0f}")
    print(f"  per-regime Sharpe: ", {k: round(v['sharpe'],2) for k,v in r['regime_performance'].items()})

show("ZERO-COST (the flattering retail backtest)", out_free)
show("REALISTIC COST (the honest one)", out_real)

print("\n--- the alpha that evaporated when costs were applied ---")
print(f"  return delta     : {out_free['report']['total_return'] - out_real['report']['total_return']:+.2%}")
print(f"  Sharpe delta     : {out_free['report']['sharpe'] - out_real['report']['sharpe']:+.2f}")
if out_real["risk_notes"]:
    print("\n--- risk events ---")
    for note in out_real["risk_notes"][:5]:
        print("  ", note)

# dump a JSON the dashboard can read
payload = {
    "equity_real": out_real["result"]["equity"].round(2).tolist(),
    "equity_free": out_free["result"]["equity"].round(2).tolist(),
    "buy_hold": out_real["buy_hold_equity"].reindex(out_real["result"].index).round(2).tolist(),
    "dates": [d.strftime("%Y-%m-%d") for d in out_real["result"].index],
    "regimes": out_real["result"]["regime"].tolist(),
    "report_real": {k: v for k, v in out_real["report"].items() if k != "regime_performance"},
    "report_free": {k: v for k, v in out_free["report"].items() if k != "regime_performance"},
    "regime_perf": out_real["report"]["regime_performance"],
}
with open("demo_results.json", "w") as f:
    json.dump(payload, f, default=str)
print("\nwrote demo_results.json")
