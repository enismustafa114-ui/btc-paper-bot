import math
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from paperbot import kraken_public as kraken
from paperbot.backtest import run_backtest
from paperbot.bot import tick
from paperbot.broker import PaperAccount, PaperBroker
from paperbot.config import load_config
from paperbot.kraken_public import Candle
from paperbot.storage import BotState, load_state
from paperbot.strategy import Signal, SmaCrossStrategy, sma

ROOT = Path(__file__).resolve().parent.parent


def make_candles(closes, start=1_700_000_000, step=14400):
    return [Candle(start + i * step, c, c, c, c, 1.0) for i, c in enumerate(closes)]


def wave(n=400):
    return [50_000 + 10_000 * math.sin(i / 25) for i in range(n)]


class TestStrategy(unittest.TestCase):
    def test_sma(self):
        self.assertEqual(sma([1, 2, 3, 4], 2), [None, 1.5, 2.5, 3.5])

    def test_crossovers(self):
        closes = [10] * 5 + [5] * 5 + [20] * 5 + [1] * 5
        sig = SmaCrossStrategy(2, 4).signals(closes)
        self.assertIn(Signal.BUY, sig)
        self.assertIn(Signal.SELL, sig)
        self.assertLess(sig.index(Signal.SELL), len(sig))

    def test_fast_must_be_smaller(self):
        with self.assertRaises(ValueError):
            SmaCrossStrategy(50, 20)


class TestBroker(unittest.TestCase):
    def test_fees_and_slippage(self):
        acc = PaperAccount(1000, 1000)
        b = PaperBroker(acc, fee_rate=0.0026, slippage_rate=0.0005)
        buy = b.buy(50_000, 0)
        self.assertAlmostEqual(buy.fill_price, 50_025)
        self.assertAlmostEqual(acc.cash, 0, places=9)
        self.assertAlmostEqual(buy.notional + buy.fee, 1000)
        sell = b.sell(50_000, 1)
        self.assertAlmostEqual(sell.fill_price, 49_975)
        # Round-Trip bei gleichem Kurs kostet ca. 2*0.26 % + 2*0.05 %
        self.assertAlmostEqual(acc.cash, 1000 / 1.0026 / 50_025 * 49_975 * (1 - 0.0026), places=6)
        self.assertLess(acc.cash, 994)
        self.assertGreater(acc.cash, 993)

    def test_no_double_buy_or_empty_sell(self):
        b = PaperBroker(PaperAccount(1000, 1000), 0.0026, 0.0005)
        self.assertIsNone(b.sell(50_000, 0))
        b.buy(50_000, 0)
        self.assertIsNone(b.buy(50_000, 1))


class TestBacktest(unittest.TestCase):
    def test_runs_and_costs_matter(self):
        candles = make_candles(wave())
        strat = SmaCrossStrategy(20, 50)
        free = run_backtest(candles, strat, 1000, 0, 0)
        costly = run_backtest(candles, strat, 1000, 0.0026, 0.0005)
        self.assertGreater(costly.n_trades, 0)
        self.assertLess(costly.final_equity, free.final_equity)


class TestSafety(unittest.TestCase):
    def test_private_endpoints_blocked(self):
        for ep in ("AddOrder", "Balance", "CancelOrder", "../private/AddOrder"):
            with self.assertRaises(PermissionError):
                kraken._public_get(ep)

    def test_config_rejects_api_keys(self):
        text = (ROOT / "config.toml").read_text() + '\n[auth]\napi_key = "abc"\n'
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "c.toml"
            p.write_text(text)
            with self.assertRaises(ValueError):
                load_config(p)

    def test_no_private_api_in_source(self):
        for f in (ROOT / "paperbot").glob("*.py"):
            src = f.read_text()
            self.assertNotIn("/0/private", src, f)
            self.assertNotIn("API-Sign", src, f)


class TestLiveTick(unittest.TestCase):
    def test_tick_trades_once_per_candle(self):
        with tempfile.TemporaryDirectory() as d:
            text = (ROOT / "config.toml").read_text()
            p = Path(d) / "config.toml"
            p.write_text(text)
            cfg = load_config(p)
            state = BotState("XBTCHF", PaperAccount(1000, 1000))
            closes = wave()
            sigs = SmaCrossStrategy(cfg.fast_period, cfg.slow_period).signals(closes)
            i = sigs.index(Signal.BUY)
            candles = make_candles(closes[: i + 1])
            self.assertEqual(tick(cfg, state, candles), Signal.BUY)
            self.assertGreater(state.account.btc, 0)
            # Gleiche Kerze nochmal -> kein weiterer Trade
            self.assertEqual(tick(cfg, state, candles), Signal.HOLD)
            self.assertEqual(len(state.account.trades), 1)
            self.assertEqual(load_state(cfg.state_file).account.btc, state.account.btc)
            self.assertTrue(cfg.trade_log.exists())

    def test_fallback_pair(self):
        with mock.patch.object(kraken, "pair_exists", side_effect=lambda p: p == "XBTUSD"):
            self.assertEqual(kraken.resolve_pair("XBTCHF", "XBTUSD"), "XBTUSD")


if __name__ == "__main__":
    unittest.main()
