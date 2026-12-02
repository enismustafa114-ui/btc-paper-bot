"""Lädt und prüft config.toml."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path

VALID_INTERVALS = {1, 5, 15, 30, 60, 240, 1440, 10080, 21600}
FORBIDDEN_KEYS = {"api_key", "api_secret", "apikey", "secret", "private_key", "key"}


@dataclass(frozen=True)
class Config:
    pair: str
    fallback_pair: str
    interval_minutes: int
    fast_period: int
    slow_period: int
    starting_capital: float
    trade_fraction: float
    fee_rate: float  # als Anteil, z. B. 0.0026
    slippage_rate: float
    poll_seconds: int
    state_file: Path
    trade_log: Path


def _check_no_secrets(d: dict, path: str = "") -> None:
    for k, v in d.items():
        if k.lower() in FORBIDDEN_KEYS:
            raise ValueError(
                f"config.toml enthält '{path}{k}'. Dieser Bot arbeitet absichtlich ohne API-Schlüssel – bitte entfernen."
            )
        if isinstance(v, dict):
            _check_no_secrets(v, f"{path}{k}.")


def load_config(path: str | Path = "config.toml") -> Config:
    path = Path(path)
    with path.open("rb") as f:
        raw = tomllib.load(f)
    _check_no_secrets(raw)
    base = path.parent
    m, s, a, c, b = raw["market"], raw["strategy"], raw["account"], raw["costs"], raw["bot"]
    cfg = Config(
        pair=m["pair"],
        fallback_pair=m["fallback_pair"],
        interval_minutes=int(m["interval_minutes"]),
        fast_period=int(s["fast_period"]),
        slow_period=int(s["slow_period"]),
        starting_capital=float(a["starting_capital"]),
        trade_fraction=float(a.get("trade_fraction", 1.0)),
        fee_rate=float(c["fee_percent"]) / 100,
        slippage_rate=float(c["slippage_percent"]) / 100,
        poll_seconds=int(b.get("poll_seconds", 300)),
        state_file=base / b["state_file"],
        trade_log=base / b["trade_log"],
    )
    if cfg.interval_minutes not in VALID_INTERVALS:
        raise ValueError(f"interval_minutes muss einer von {sorted(VALID_INTERVALS)} sein")
    if cfg.fast_period >= cfg.slow_period:
        raise ValueError("fast_period muss kleiner als slow_period sein")
    if cfg.slow_period > 700:
        raise ValueError("slow_period zu groß: Kraken liefert höchstens 720 Kerzen")
    if cfg.starting_capital <= 0:
        raise ValueError("starting_capital muss > 0 sein")
    return cfg
