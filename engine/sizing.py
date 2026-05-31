"""
sizing.py — Signal-to-position layer.

Kronos (or any forecaster) gives you an expected forward return and a
measure of uncertainty. This module turns that into a *position size*.
A forecast is not a trade until you've decided how much to bet.

Two desk-standard sizing rules, both capped:
  - Volatility targeting: size so each position contributes a target
    risk budget. Calmer assets get bigger size, wild ones get smaller.
  - Fractional Kelly: bet proportional to edge/variance, scaled down
    (full Kelly is too aggressive for anyone who wants to survive).

Critical gate: if the expected move is smaller than the round-trip
cost, size = 0. This is the line most retail systems never draw, and
it's why they slowly bleed. You do not trade a forecast you can't
capture after frictions.
"""

from __future__ import annotations
from dataclasses import dataclass
import numpy as np


@dataclass
class SizingConfig:
    method: str = "vol_target"          # "vol_target" | "kelly" | "fixed"
    target_vol_annual: float = 0.15     # 15% annualized vol budget per position
    kelly_fraction: float = 0.25        # quarter-Kelly; never go full
    max_position_pct: float = 0.20      # hard cap: 20% of equity in one name
    min_edge_after_cost_bps: float = 5.0  # must clear cost + this cushion
    bars_per_year: float = 252.0        # daily; set to 252*78 for 5-min, etc.

    def confidence_scale(self, up_prob: float) -> float:
        """Map a directional probability (0..1) to a 0..1 conviction.
        0.5 => no conviction => 0 size. Symmetric around 0.5."""
        return float(np.clip(abs(up_prob - 0.5) * 2.0, 0.0, 1.0))

    def size(self, *, expected_return: float, pred_vol_bar: float,
             round_trip_cost_bps: float, up_prob: float | None = None) -> float:
        """Return target position as a FRACTION of equity (signed).
        expected_return: forecast return over the holding horizon (decimal)
        pred_vol_bar:    forecast per-bar volatility (decimal stdev)
        round_trip_cost_bps: in+out cost estimate for this trade
        up_prob:         optional P(up) from the model's MC paths
        """
        direction = np.sign(expected_return)
        if direction == 0:
            return 0.0

        # --- COST GATE: the single most important check ---
        edge_bps = abs(expected_return) * 1e4
        if edge_bps < round_trip_cost_bps + self.min_edge_after_cost_bps:
            return 0.0  # forecast too small to capture; stand aside

        if self.method == "fixed":
            raw = direction * self.max_position_pct

        elif self.method == "kelly":
            # Kelly fraction ~ edge / variance, per-bar terms
            var = max(pred_vol_bar ** 2, 1e-8)
            kelly = expected_return / var
            raw = direction * self.kelly_fraction * abs(kelly)

        else:  # vol_target
            target_vol_bar = self.target_vol_annual / np.sqrt(self.bars_per_year)
            vol = max(pred_vol_bar, 1e-6)
            raw = direction * (target_vol_bar / vol)

        # scale by directional conviction if the model gave us one
        if up_prob is not None:
            raw *= self.confidence_scale(up_prob)

        # hard cap
        return float(np.clip(raw, -self.max_position_pct, self.max_position_pct))
