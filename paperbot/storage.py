"""Speichert den virtuellen Kontostand (JSON) und protokolliert Trades (CSV)."""

from __future__ import annotations

import csv
import json
import os
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

from .broker import PaperAccount, Trade


@dataclass
class BotState:
    pair: str
    account: PaperAccount
    last_candle_time: int | None = None

    def to_dict(self) -> dict:
        return {"pair": self.pair, "last_candle_time": self.last_candle_time, "account": self.account.to_dict()}

    @classmethod
    def from_dict(cls, d: dict) -> "BotState":
        return cls(pair=d["pair"], account=PaperAccount.from_dict(d["account"]), last_candle_time=d.get("last_candle_time"))


def load_state(path: Path) -> BotState | None:
    if not path.exists():
        return None
    with path.open("r", encoding="utf-8") as f:
        return BotState.from_dict(json.load(f))


def save_state(path: Path, state: BotState) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(state.to_dict(), f, indent=2)
    os.replace(tmp, path)  # atomar, damit kein halber Kontostand entsteht


def fmt_time(ts: int) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def append_trade_log(path: Path, trade: Trade, pair: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        row = asdict(trade)
        if new:
            w.writerow(["time_utc", "pair", *row.keys()])
        w.writerow([fmt_time(trade.time), pair, *row.values()])
