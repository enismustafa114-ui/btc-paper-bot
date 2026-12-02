"""Strategie: Kreuzung zweier einfacher gleitender Durchschnitte (SMA).

- Golden Cross: schneller SMA kreuzt den langsamen von unten nach oben -> KAUFEN
- Death Cross:  schneller SMA kreuzt den langsamen von oben nach unten -> VERKAUFEN
"""

from __future__ import annotations

from enum import Enum


class Signal(str, Enum):
    BUY = "BUY"
    SELL = "SELL"
    HOLD = "HOLD"


def sma(values: list[float], period: int) -> list[float | None]:
    """Einfacher gleitender Durchschnitt. Die ersten (period-1) Werte sind None."""
    if period <= 0:
        raise ValueError("period muss > 0 sein")
    out: list[float | None] = [None] * len(values)
    running = 0.0
    for i, v in enumerate(values):
        running += v
        if i >= period:
            running -= values[i - period]
        if i >= period - 1:
            out[i] = running / period
    return out


class SmaCrossStrategy:
    def __init__(self, fast_period: int, slow_period: int):
        if fast_period >= slow_period:
            raise ValueError("fast_period muss kleiner als slow_period sein")
        self.fast_period = fast_period
        self.slow_period = slow_period

    @property
    def warmup(self) -> int:
        """Anzahl Kerzen, die mindestens nötig sind, um eine Kreuzung zu erkennen."""
        return self.slow_period + 1

    def signals(self, closes: list[float]) -> list[Signal]:
        """Signal für jede Kerze (bewertet am Schlusskurs dieser Kerze)."""
        fast = sma(closes, self.fast_period)
        slow = sma(closes, self.slow_period)
        out = [Signal.HOLD] * len(closes)
        for i in range(1, len(closes)):
            if None in (fast[i - 1], slow[i - 1], fast[i], slow[i]):
                continue
            prev_diff = fast[i - 1] - slow[i - 1]
            diff = fast[i] - slow[i]
            if prev_diff <= 0 < diff:
                out[i] = Signal.BUY
            elif prev_diff >= 0 > diff:
                out[i] = Signal.SELL
        return out

    def latest_signal(self, closes: list[float]) -> Signal:
        if len(closes) < self.warmup:
            return Signal.HOLD
        return self.signals(closes)[-1]
