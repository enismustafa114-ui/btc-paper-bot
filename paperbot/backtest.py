"""Backtest: spielt die Strategie über historische Kerzen durch – mit denselben
Gebühren und derselben Slippage wie im Live-Paper-Trading."""

from __future__ import annotations

from dataclasses import dataclass

from .broker import PaperAccount, PaperBroker
from .kraken_public import Candle
from .strategy import SmaCrossStrategy, Signal


@dataclass
class BacktestResult:
    account: PaperAccount
    final_equity: float
    return_pct: float
    buy_and_hold_pct: float
    max_drawdown_pct: float
    n_trades: int
    win_rate_pct: float | None


def run_backtest(
    candles: list[Candle],
    strategy: SmaCrossStrategy,
    starting_capital: float,
    fee_rate: float,
    slippage_rate: float,
    trade_fraction: float = 1.0,
) -> BacktestResult:
    if len(candles) < strategy.warmup:
        raise ValueError(f"Zu wenige Kerzen ({len(candles)}) – mindestens {strategy.warmup} nötig.")
    account = PaperAccount(starting_capital=starting_capital, cash=starting_capital)
    broker = PaperBroker(account, fee_rate, slippage_rate, trade_fraction)
    closes = [c.close for c in candles]
    signals = strategy.signals(closes)

    peak = starting_capital
    max_dd = 0.0
    for candle, sig in zip(candles, signals):
        if sig is Signal.BUY and not broker.in_position:
            broker.buy(candle.close, candle.time)
        elif sig is Signal.SELL and broker.in_position:
            broker.sell(candle.close, candle.time)
        eq = account.equity(candle.close)
        peak = max(peak, eq)
        max_dd = max(max_dd, (peak - eq) / peak)

    final_equity = account.equity(closes[-1])
    # Buy & Hold zum Vergleich (ebenfalls mit Kaufkosten)
    bh_qty = starting_capital / (1 + fee_rate) / (closes[0] * (1 + slippage_rate))
    bh_equity = bh_qty * closes[-1]

    # Gewinnquote: jedes Kauf-/Verkaufspaar ist ein abgeschlossener Trade
    wins = total = 0
    buy_cost = None
    for t in account.trades:
        if t.side == "BUY":
            buy_cost = t.notional + t.fee
        elif buy_cost is not None:
            total += 1
            wins += (t.notional - t.fee) > buy_cost
            buy_cost = None

    return BacktestResult(
        account=account,
        final_equity=final_equity,
        return_pct=(final_equity / starting_capital - 1) * 100,
        buy_and_hold_pct=(bh_equity / starting_capital - 1) * 100,
        max_drawdown_pct=max_dd * 100,
        n_trades=len(account.trades),
        win_rate_pct=(wins / total * 100) if total else None,
    )
