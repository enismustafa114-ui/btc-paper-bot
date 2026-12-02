#!/usr/bin/env python3
"""BTC-Paper-Trading-Bot – NUR SPIELGELD.

Befehle:
  python main.py run        Einen Durchlauf ausführen (neue Kerze prüfen, ggf. virtuell handeln)
  python main.py loop       Dauerbetrieb: alle poll_seconds einen Durchlauf
  python main.py status     Virtuellen Kontostand und Trades anzeigen
  python main.py backtest   Strategie auf den letzten ~720 Kerzen testen
  python main.py reset      Spielgeld-Konto zurücksetzen
"""

from __future__ import annotations

import argparse
import logging
import sys
import time

from paperbot import kraken_public as kraken
from paperbot.backtest import run_backtest
from paperbot.bot import init_state, tick
from paperbot.config import load_config
from paperbot.storage import fmt_time, load_state
from paperbot.strategy import SmaCrossStrategy

BANNER = "*** PAPER TRADING – nur Spielgeld, keine echten Orders, keine API-Schlüssel ***"


def cmd_run(cfg) -> None:
    tick(cfg, init_state(cfg))


def cmd_loop(cfg) -> None:
    state = init_state(cfg)
    logging.info("Dauerbetrieb gestartet (alle %ds). Beenden mit Strg+C.", cfg.poll_seconds)
    while True:
        try:
            tick(cfg, state)
        except kraken.KrakenError as exc:
            logging.error("%s – neuer Versuch beim nächsten Durchlauf.", exc)
        time.sleep(cfg.poll_seconds)


def cmd_status(cfg) -> None:
    state = load_state(cfg.state_file)
    if state is None:
        print("Noch kein Konto vorhanden. Starte mit: python main.py run")
        return
    cur = kraken.quote_currency(state.pair)
    acc = state.account
    try:
        price = kraken.fetch_ohlc(state.pair, cfg.interval_minutes, closed_only=False)[-1].close
    except kraken.KrakenError as exc:
        print(f"(Aktueller Kurs nicht abrufbar: {exc})")
        price = acc.trades[-1].market_price if acc.trades else 0.0
    eq = acc.equity(price)
    print(f"Paar:            {state.pair}")
    print(f"Kurs:            {price:,.2f} {cur}")
    print(f"Geld:            {acc.cash:,.2f} {cur}")
    print(f"BTC:             {acc.btc:.8f}")
    print(f"Gesamtwert:      {eq:,.2f} {cur}  ({(eq / acc.starting_capital - 1) * 100:+.2f} %)")
    print(f"Bezahlte Gebühren: {acc.total_fees:,.2f} {cur}")
    if state.last_candle_time:
        print(f"Letzte Kerze:    {fmt_time(state.last_candle_time)}")
    print(f"\nTrades ({len(acc.trades)}):")
    for t in acc.trades[-20:]:
        print(f"  {fmt_time(t.time)}  {t.side:4}  {t.btc_amount:.6f} BTC @ {t.fill_price:,.2f}  Gebühr {t.fee:.2f}")


def cmd_backtest(cfg) -> None:
    pair = kraken.resolve_pair(cfg.pair, cfg.fallback_pair)
    cur = kraken.quote_currency(pair)
    candles = kraken.fetch_ohlc(pair, cfg.interval_minutes)
    strat = SmaCrossStrategy(cfg.fast_period, cfg.slow_period)
    res = run_backtest(candles, strat, cfg.starting_capital, cfg.fee_rate, cfg.slippage_rate, cfg.trade_fraction)
    print(f"Backtest {pair}, {cfg.interval_minutes}-Min-Kerzen, SMA {cfg.fast_period}/{cfg.slow_period}")
    print(f"Zeitraum:        {fmt_time(candles[0].time)} bis {fmt_time(candles[-1].time)} ({len(candles)} Kerzen)")
    print(f"Kosten:          Gebühr {cfg.fee_rate * 100:.2f} %, Slippage {cfg.slippage_rate * 100:.2f} % pro Trade")
    print(f"Startkapital:    {cfg.starting_capital:,.2f} {cur}")
    print(f"Endwert:         {res.final_equity:,.2f} {cur}  ({res.return_pct:+.2f} %)")
    print(f"Buy & Hold:      {res.buy_and_hold_pct:+.2f} %")
    print(f"Max. Drawdown:   {res.max_drawdown_pct:.2f} %")
    print(f"Trades:          {res.n_trades}  | Gebühren gesamt: {res.account.total_fees:,.2f} {cur}")
    if res.win_rate_pct is not None:
        print(f"Gewinnquote:     {res.win_rate_pct:.0f} % der abgeschlossenen Trades")
    for t in res.account.trades:
        print(f"  {fmt_time(t.time)}  {t.side:4}  @ {t.fill_price:,.2f}  -> Geld {t.cash_after:,.2f}, BTC {t.btc_after:.6f}")


def cmd_reset(cfg) -> None:
    if cfg.state_file.exists():
        answer = input("Spielgeld-Konto wirklich zurücksetzen? (ja/nein) ")
        if answer.strip().lower() != "ja":
            print("Abgebrochen.")
            return
        cfg.state_file.unlink()
    if cfg.trade_log.exists():
        cfg.trade_log.rename(cfg.trade_log.with_name(f"trades_{int(time.time())}.csv"))
    print("Zurückgesetzt. Beim nächsten 'run' startest du wieder mit dem Startkapital.")


def main() -> int:
    parser = argparse.ArgumentParser(description=BANNER)
    parser.add_argument("command", choices=["run", "loop", "status", "backtest", "reset"])
    parser.add_argument("--config", default="config.toml", help="Pfad zur Konfigurationsdatei")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", datefmt="%Y-%m-%d %H:%M:%S")
    print(BANNER)
    cfg = load_config(args.config)
    commands = {"run": cmd_run, "loop": cmd_loop, "status": cmd_status, "backtest": cmd_backtest, "reset": cmd_reset}
    try:
        commands[args.command](cfg)
    except kraken.KrakenError as exc:
        logging.error("%s", exc)
        return 1
    except KeyboardInterrupt:
        print("\nBeendet.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
