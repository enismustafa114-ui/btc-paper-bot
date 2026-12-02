"""Live-Paper-Trading: holt neue Kerzen, prüft das Signal und führt
virtuelle Trades auf dem Spielgeld-Konto aus."""

from __future__ import annotations

import logging

from . import kraken_public as kraken
from .broker import PaperAccount, PaperBroker
from .config import Config
from .storage import BotState, append_trade_log, fmt_time, load_state, save_state
from .strategy import Signal, SmaCrossStrategy

log = logging.getLogger("paperbot")


def init_state(cfg: Config) -> BotState:
    state = load_state(cfg.state_file)
    if state is None:
        pair = kraken.resolve_pair(cfg.pair, cfg.fallback_pair)
        if pair != cfg.pair:
            log.warning("%s nicht verfügbar – verwende %s (Kapital dann in %s).", cfg.pair, pair, kraken.quote_currency(pair))
        acc = PaperAccount(starting_capital=cfg.starting_capital, cash=cfg.starting_capital)
        state = BotState(pair=pair, account=acc)
        save_state(cfg.state_file, state)
        log.info("Neues Spielgeld-Konto angelegt: %.2f %s", cfg.starting_capital, kraken.quote_currency(pair))
    return state


def tick(cfg: Config, state: BotState, candles: list[kraken.Candle] | None = None) -> Signal:
    """Ein Durchlauf. Handelt nur, wenn seit dem letzten Durchlauf eine neue
    Kerze abgeschlossen wurde. `candles` kann für Tests vorgegeben werden."""
    strategy = SmaCrossStrategy(cfg.fast_period, cfg.slow_period)
    broker = PaperBroker(state.account, cfg.fee_rate, cfg.slippage_rate, cfg.trade_fraction)
    if candles is None:
        candles = kraken.fetch_ohlc(state.pair, cfg.interval_minutes)
    if len(candles) < strategy.warmup:
        log.warning("Nur %d Kerzen – zu wenig für SMA %d.", len(candles), cfg.slow_period)
        return Signal.HOLD

    last = candles[-1]
    if state.last_candle_time == last.time:
        log.info("Keine neue abgeschlossene Kerze seit %s.", fmt_time(last.time))
        return Signal.HOLD

    signal = strategy.latest_signal([c.close for c in candles])
    cur = kraken.quote_currency(state.pair)
    log.info("Kerze %s | Schluss %.2f %s | Signal: %s", fmt_time(last.time), last.close, cur, signal.value)

    trade = None
    if signal is Signal.BUY and not broker.in_position:
        trade = broker.buy(last.close, last.time)
    elif signal is Signal.SELL and broker.in_position:
        trade = broker.sell(last.close, last.time)

    if trade:
        append_trade_log(cfg.trade_log, trade, state.pair)
        log.info(
            "[PAPER] %s %.6f BTC @ %.2f (Markt %.2f) | Gebühr %.2f %s",
            trade.side, trade.btc_amount, trade.fill_price, trade.market_price, trade.fee, cur,
        )

    state.last_candle_time = last.time
    save_state(cfg.state_file, state)
    acc = state.account
    log.info(
        "Konto: %.2f %s + %.6f BTC = %.2f %s (Start %.2f)",
        acc.cash, cur, acc.btc, acc.equity(last.close), cur, acc.starting_capital,
    )
    return signal
