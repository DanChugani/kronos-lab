"""
run_db.py — end-to-end run against Supabase.

Loads bars from the DB, runs the backtest, and logs the run + results
back to the DB. Uses the DB's own trial count for an honest deflated
Sharpe. Swap momentum_signal for make_cached_kronos_signal once Kronos
is installed.

Usage:
    export SUPABASE_URL=... SUPABASE_KEY=<service-role>
    python run_db.py AAPL --label "momentum baseline"
"""
import argparse
import json
from engine import store
from engine.backtest import run_backtest, BacktestConfig, momentum_signal


def main(symbol, interval, label):
    df = store.load_bars(symbol, interval)

    # honest trial count: how many configs already run on this symbol (+1 for this one)
    n_trials = store.trials_for(symbol) + 1
    cfg = BacktestConfig(n_trials_assumed=n_trials)

    signal = momentum_signal   # -> make_cached_kronos_signal(predictor, symbol) when ready
    out = run_backtest(df, signal, cfg)
    rep = out["report"]

    run_row = {
        "label": label, "symbol": symbol, "interval": interval,
        "signal_type": "momentum",
        "config": {"lookback": cfg.lookback, "sizing": cfg.sizing.method,
                   "half_spread_bps": cfg.cost.half_spread_bps,
                   "impact_coef": cfg.cost.impact_coef,
                   "max_position_pct": cfg.sizing.max_position_pct},
        "start_ts": df.index[0].isoformat(), "end_ts": df.index[-1].isoformat(),
    }
    result_row = {
        "total_return": rep["total_return"], "buy_hold_return": rep["buy_hold_return"],
        "sharpe": rep["sharpe"], "sortino": rep["sortino"],
        "deflated_sharpe": rep["deflated_sharpe"], "max_drawdown": rep["max_drawdown"],
        "recovery_bars": rep["recovery_bars"], "hit_rate": rep["hit_rate"],
        "win_loss_ratio": rep["win_loss_ratio"], "turnover": rep["turnover"],
        "total_costs_paid": rep["total_costs_paid"], "beat_buy_hold": rep["beat_buy_hold"],
        "n_trials_assumed": n_trials, "regime_perf": rep["regime_performance"],
        "equity_curve": {"dates": [d.strftime("%Y-%m-%d") for d in out["result"].index],
                         "equity": out["result"]["equity"].round(2).tolist()},
    }
    rid = store.save_run(run_row, result_row)
    print(f"run {rid} logged for {symbol}")
    print(f"  Sharpe {rep['sharpe']:.2f} | deflated {rep['deflated_sharpe']:.3f} "
          f"(over {n_trials} trials) | beats B&H: {rep['beat_buy_hold']}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("symbol")
    ap.add_argument("--interval", default="1d")
    ap.add_argument("--label", default=None)
    a = ap.parse_args()
    main(a.symbol, a.interval, a.label)
