# Kronos Lab — a desk-grade wrapper for the Kronos forecasting model

[shiyu-coder/Kronos](https://github.com/shiyu-coder/Kronos) is a strong
*forecaster*. It is not a *trading strategy*. The repo says so itself: its
backtest doesn't model transaction costs, slippage, or market impact, and its
top-K strategy is "a basic starting point."

This project is the 90% that turns a forecast into something you could
defend on a trading desk. **The model is the easy part; the wrapper is the
edge — and the wrapper is also what keeps you solvent.**

## What this adds over the original repo

| Gap in Kronos repo | What Kronos Lab adds |
|---|---|
| No transaction costs | `costs.py` — half-spread + commission + SEC/TAF fees + **square-root market impact** that scales with your size vs. volume |
| Backtest fills at decision price (look-ahead) | `backtest.py` — **strict next-bar-open fills**, the single biggest fix |
| Naive top-K, no sizing | `sizing.py` — vol-targeting / fractional Kelly + a hard **cost gate** (don't trade a move smaller than its round-trip cost) |
| No risk management | `risk.py` — per-trade stops, **daily drawdown kill-switch**, exposure caps, data-anomaly circuit breaker |
| Blended performance only | `regimes.py` + per-regime Sharpe — see where it works and where it bleeds |
| Cumulative-return curve only | `metrics.py` — Sortino, drawdown+recovery, turnover, hit/win-loss, and **deflated Sharpe** that punishes overfitting across configs |
| Single in-sample run | `walk_forward()` — rolling out-of-sample evaluation |

## Layout

```
engine/
  costs.py           # transaction-cost model (build this first, trust it most)
  sizing.py          # forecast -> position size, with the cost gate
  risk.py            # hard controls that override the signal
  regimes.py         # trend / chop / high-vol tagging (no look-ahead)
  metrics.py         # honest attribution incl. deflated Sharpe
  backtest.py        # the engine: next-bar fills, walk-forward, signal-agnostic
  kronos_adapter.py  # wire the REAL Kronos model in as a signal function
demo.py              # synthetic data; shows cost model killing fake alpha
build_dashboard.py   # renders the HTML dashboard from results
kronos_lab_dashboard.html  # standalone UI for inputs + results
```

## Quickstart

```bash
pip install numpy pandas scipy
python demo.py            # runs baseline momentum, writes demo_results.json
python build_dashboard.py # regenerates the dashboard
```

Open `kronos_lab_dashboard.html` in any browser.

## Plugging in the real Kronos model

```python
from engine.backtest import run_backtest, walk_forward, BacktestConfig
from engine.kronos_adapter import load_kronos, make_kronos_signal

predictor = load_kronos("NeoQuasar/Kronos-small", device="cuda:0")
signal = make_kronos_signal(predictor, pred_len=1, sample_count=30)

out = walk_forward(your_ohlcv_df, signal, BacktestConfig(n_trials_assumed=20))
print(out["report"])
```

`make_kronos_signal` calls Kronos repeatedly to build a distribution of
forecast paths, then hands the engine three numbers: expected return, the
dispersion across paths (the model's own uncertainty), and the fraction of
paths that finish up (directional confidence). The sizing layer bets small
when the paths fan out — which is exactly the behavior you want.

## Running off Supabase (DB-backed)

Three layers live in the `kronos-lab` Supabase project: `bars` (OHLCV),
`forecasts` (cached Kronos output), `runs`/`run_results` (logged backtests).

```bash
export SUPABASE_URL="https://hlpkyecxhpaisefsvhag.supabase.co"
export SUPABASE_KEY="<service-role key>"   # server-side only, never ship to a browser
pip install supabase yfinance

python seed_bars.py AAPL MSFT SPY --start 2018-01-01 --end 2024-01-01
python run_db.py AAPL --label "momentum baseline"
```

`run_db.py` loads bars from the DB, runs the backtest, and logs the run +
results. It pulls the **honest trial count** from the DB (`trials_for`)
so the deflated Sharpe reflects how many configs you've actually tried —
the schema stops you fooling yourself about overfitting.

The forecast cache is the big win on CPU: `make_cached_kronos_signal()`
checks the DB before computing, so an identical (symbol, window, params)
request is a single read instead of `sample_count` slow model calls.

**Security note:** RLS is currently disabled on these tables. If only your
server-side service-role process touches the DB and the anon key never
leaks, that's a defensible convenience. Otherwise enable RLS with policies
before exposing the anon key anywhere. See the schema notes.

## The honest part

Set `n_trials_assumed` to the number of configurations you actually tried.
The deflated Sharpe will collapse toward 0.5 (coin-flip) as that rises. If
your strategy can't keep a deflated Sharpe above ~0.6 *after* costs *and*
beat buy-and-hold *and* hold up across regimes, you don't have an edge yet —
you have an overfit. That verdict is the most valuable output here.

## Build order if you take this further

1. **Get real data** (US equities: adjusted OHLCV, survivorship-bias-free).
2. **Calibrate the cost model** to your actual broker/venue fills.
3. **Walk-forward only.** Never tune on the test segment.
4. **Paper-trade for months** before a cent of real capital.

Not investment advice.
