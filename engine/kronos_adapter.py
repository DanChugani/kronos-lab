"""
kronos_adapter.py — Wire the real Kronos model in as a signal function.

This is the bridge between shiyu-coder/Kronos and the backtest engine.
Kronos forecasts OHLC *paths*; a trader doesn't trade a path, they
trade an expected return + an uncertainty. This adapter converts the
model's Monte-Carlo sample paths into exactly the three numbers the
sizing layer needs:

    expected_return  — mean forecast return over the holding horizon
    pred_vol_bar     — dispersion across MC paths (model's own uncertainty)
    up_prob          — fraction of paths that finish above the last close

That last quantity is the model's confidence, and the sizing layer
scales position by it. When Kronos is unsure, paths fan out, up_prob
nears 0.5, and you bet small. That's the behavior you want.

NOTE: import is lazy so the engine runs without torch installed.
Install Kronos per its README, then pass make_kronos_signal(...) as
the signal_fn to run_backtest / walk_forward.
"""

from __future__ import annotations
import numpy as np
import pandas as pd


def make_kronos_signal(predictor, *, pred_len: int = 1, sample_count: int = 30,
                       T: float = 1.0, top_p: float = 0.9):
    """Return a signal_fn closure backed by a loaded KronosPredictor.

    predictor: an instance of model.KronosPredictor (see Kronos README)
    pred_len:  forecast horizon in bars = your holding period
    sample_count: number of MC paths; more = better uncertainty estimate
    """
    def signal_fn(window: pd.DataFrame) -> tuple[float, float, float]:
        cols = ["open", "high", "low", "close"]
        extra = [c for c in ("volume", "amount") if c in window.columns]
        x_df = window[cols + extra].reset_index(drop=True)
        x_ts = pd.Series(window.index)
        last_close = float(window["close"].iloc[-1])

        # future timestamps: extrapolate the bar spacing
        step = window.index[-1] - window.index[-2]
        y_ts = pd.Series([window.index[-1] + step * (i + 1) for i in range(pred_len)])

        # Kronos returns one averaged path per call; call repeatedly to
        # build a distribution of terminal returns.
        terminal_returns = []
        for _ in range(sample_count):
            pred = predictor.predict(
                df=x_df, x_timestamp=x_ts, y_timestamp=y_ts,
                pred_len=pred_len, T=T, top_p=top_p, sample_count=1)
            terminal = float(pred["close"].iloc[-1])
            terminal_returns.append(terminal / last_close - 1)

        tr = np.array(terminal_returns)
        expected_return = float(tr.mean())
        pred_vol_bar = float(tr.std() / np.sqrt(max(pred_len, 1)))
        up_prob = float((tr > 0).mean())
        return expected_return, pred_vol_bar, up_prob

    return signal_fn


def make_cached_kronos_signal(predictor, symbol: str, *, interval: str = "1d",
                              model_name: str = "NeoQuasar/Kronos-small",
                              pred_len: int = 1, sample_count: int = 30,
                              T: float = 1.0, top_p: float = 0.9):
    """Like make_kronos_signal, but checks the Supabase forecast cache
    first. On CPU — where each forecast is slow — this is the single
    biggest speedup: an identical (symbol, window, params) request is a
    DB read instead of `sample_count` model calls."""
    from . import store

    def signal_fn(window):
        decision_ts = window.index[-1]
        key = {
            "symbol": symbol, "interval": interval,
            "decision_ts": decision_ts.isoformat(), "model_name": model_name,
            "lookback": len(window), "pred_len": pred_len,
            "sample_count": sample_count, "temperature": T, "top_p": top_p,
        }
        hit = store.get_cached_forecast(key)
        if hit:
            return (hit["expected_return"], hit["pred_vol_bar"], hit["up_prob"])

        # miss -> compute with the raw signal, then persist
        raw = make_kronos_signal(predictor, pred_len=pred_len,
                                 sample_count=sample_count, T=T, top_p=top_p)
        exp_ret, vol, up = raw(window)
        store.save_forecast({**key,
                             "expected_return": exp_ret,
                             "pred_vol_bar": vol, "up_prob": up})
        return exp_ret, vol, up

    return signal_fn


def load_kronos(model_name: str = "NeoQuasar/Kronos-small",
                tokenizer_name: str = "NeoQuasar/Kronos-Tokenizer-base",
                device: str = "cpu", max_context: int = 512):
    """Convenience loader. Requires the Kronos package + torch installed
    from the repo. Lazy import keeps the rest of the engine dependency-free."""
    from model import Kronos, KronosTokenizer, KronosPredictor  # type: ignore
    tokenizer = KronosTokenizer.from_pretrained(tokenizer_name)
    model = Kronos.from_pretrained(model_name)
    return KronosPredictor(model, tokenizer, device=device, max_context=max_context)
