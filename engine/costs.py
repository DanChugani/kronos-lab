"""
costs.py — Realistic transaction-cost model for US equities.

This is the most important file in the project. A trader's instinct:
build the cost model BEFORE you trust any signal, because 50-80% of
apparent alpha typically dies here. Every fill is charged:

  1. Half-spread crossing (you pay to take liquidity)
  2. Commission / SEC+TAF regulatory fees
  3. Slippage that GROWS with your size relative to available volume
     (square-root market-impact law, the standard desk approximation)

Nothing in here looks at the future. Fills happen at the NEXT bar's
open, never at the close you made the decision on. That single rule
kills the most common look-ahead bug in retail backtests.
"""

from __future__ import annotations
from dataclasses import dataclass


@dataclass
class CostModel:
    # --- Spread ---
    # Effective half-spread in basis points. Large-cap US ~1-2bp,
    # small/mid-cap 5-20bp+. You PAY this every time you cross.
    half_spread_bps: float = 2.0

    # --- Commission / fees ---
    commission_per_share: float = 0.005      # typical retail/pro per-share
    min_commission: float = 1.0              # floor per order
    sec_fee_rate: float = 0.0000278          # SEC fee on sells (notional)
    taf_per_share: float = 0.000166          # FINRA TAF on sells

    # --- Market impact (slippage) ---
    # Square-root law: impact_bps = coef * sqrt(order_value / ADV_value)
    # coef ~ 10 is a common starting calibration; TUNE to your venue.
    impact_coef: float = 10.0

    def fill_price(self, ref_price: float, side: int) -> float:
        """Apply half-spread to the reference (next-bar open) price.
        side = +1 buy (pay up), -1 sell (receive less)."""
        return ref_price * (1 + side * self.half_spread_bps / 1e4)

    def slippage_bps(self, order_value: float, bar_dollar_volume: float) -> float:
        """Square-root market-impact in bps. Bigger order vs available
        liquidity => more slippage. Guards against zero-volume bars."""
        if bar_dollar_volume <= 0:
            return 50.0  # punishing default for illiquid/halted bars
        participation = order_value / bar_dollar_volume
        return self.impact_coef * (participation ** 0.5)

    def total_cost(self, shares: float, ref_price: float, side: int,
                   bar_dollar_volume: float) -> dict:
        """Return a full cost breakdown for one fill, in dollars.
        Everything a desk would want itemized."""
        shares = abs(shares)
        spread_fill = self.fill_price(ref_price, side)
        notional = shares * ref_price

        # spread cost = difference between fill and mid
        spread_cost = abs(spread_fill - ref_price) * shares

        # impact
        slip_bps = self.slippage_bps(notional, bar_dollar_volume)
        impact_cost = notional * slip_bps / 1e4

        # commission
        commission = max(self.min_commission, shares * self.commission_per_share)

        # regulatory (sells only)
        reg = 0.0
        if side < 0:
            reg = notional * self.sec_fee_rate + shares * self.taf_per_share

        total = spread_cost + impact_cost + commission + reg
        # effective execution price including all frictions
        eff_price = spread_fill + side * (impact_cost / shares if shares else 0)

        return {
            "shares": shares,
            "ref_price": ref_price,
            "effective_price": eff_price,
            "spread_cost": spread_cost,
            "impact_cost": impact_cost,
            "commission": commission,
            "regulatory": reg,
            "total_cost": total,
            "cost_bps": (total / notional * 1e4) if notional else 0.0,
        }
