"""
risk.py — Hard risk controls that sit OUTSIDE the model.

A forecaster has no instinct for "something is wrong today." You encode
that yourself. These guards are what turn a bad week into a survivable
one instead of a terminal one. They override the signal, always.

  - Per-trade stop loss
  - Daily drawdown kill-switch (flatten + halt for the day)
  - Max gross exposure cap
  - Data-staleness / anomaly circuit breaker (flatten if inputs look wrong)
"""

from __future__ import annotations
from dataclasses import dataclass, field


@dataclass
class RiskConfig:
    stop_loss_pct: float = 0.05            # per-position stop
    take_profit_pct: float = 0.15          # optional profit lock
    max_daily_drawdown_pct: float = 0.03   # kill-switch for the day
    max_gross_exposure: float = 1.0        # sum |weights| <= this (1.0 = no leverage)
    max_bar_return_anomaly: float = 0.25   # a single-bar move > this => suspect data


@dataclass
class RiskState:
    halted_today: bool = False
    day_start_equity: float = 0.0
    day_key: str = ""
    notes: list = field(default_factory=list)


class RiskManager:
    def __init__(self, cfg: RiskConfig):
        self.cfg = cfg
        self.state = RiskState()

    def new_day(self, day_key: str, equity: float):
        self.state.halted_today = False
        self.state.day_start_equity = equity
        self.state.day_key = day_key

    def check_drawdown(self, equity: float) -> bool:
        """Return True if the daily kill-switch trips. Flatten everything."""
        if self.state.day_start_equity <= 0:
            return False
        dd = (equity - self.state.day_start_equity) / self.state.day_start_equity
        if dd <= -self.cfg.max_daily_drawdown_pct:
            self.state.halted_today = True
            self.state.notes.append(f"{self.state.day_key}: daily DD kill-switch ({dd:.2%})")
            return True
        return False

    def check_data_anomaly(self, bar_return: float) -> bool:
        """Flatten if a bar move is implausibly large => bad/halted feed."""
        if abs(bar_return) > self.cfg.max_bar_return_anomaly:
            self.state.notes.append(
                f"{self.state.day_key}: data anomaly, bar move {bar_return:.2%} — flattening")
            return True
        return False

    def apply_stops(self, entry_price: float, current_price: float, side: int) -> str | None:
        """Return 'stop' or 'take_profit' if a level is breached, else None."""
        if entry_price <= 0:
            return None
        ret = side * (current_price - entry_price) / entry_price
        if ret <= -self.cfg.stop_loss_pct:
            return "stop"
        if ret >= self.cfg.take_profit_pct:
            return "take_profit"
        return None

    def cap_exposure(self, target_weight: float, existing_gross: float) -> float:
        """Trim a target weight so total gross stays within the cap."""
        room = max(0.0, self.cfg.max_gross_exposure - existing_gross)
        if abs(target_weight) <= room:
            return target_weight
        return room * (1 if target_weight >= 0 else -1)
