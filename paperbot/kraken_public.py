"""Zugriff auf die ÖFFENTLICHE Kraken-REST-API (ohne Login, ohne API-Schlüssel).

Sicherheitsprinzip: Dieses Modul kann technisch nur Endpunkte unter
/0/public/ aufrufen. Private Endpunkte (Kontostand, Orders, ...) sind
gesperrt, und es werden keinerlei Authentifizierungs-Header gesendet.
Der Bot kann daher keine echten Orders platzieren.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

BASE_URL = "https://api.kraken.com"
PUBLIC_PREFIX = "/0/public/"
ALLOWED_ENDPOINTS = {"OHLC", "AssetPairs", "Time", "Ticker"}


class KrakenError(RuntimeError):
    pass


@dataclass(frozen=True)
class Candle:
    time: int  # Startzeit der Kerze (Unix-Sekunden, UTC)
    open: float
    high: float
    low: float
    close: float
    volume: float


def _public_get(endpoint: str, params: dict | None = None, timeout: float = 15.0) -> dict:
    if endpoint not in ALLOWED_ENDPOINTS:
        raise PermissionError(f"Endpunkt '{endpoint}' ist nicht freigegeben (nur öffentliche Daten erlaubt).")
    path = PUBLIC_PREFIX + endpoint
    url = BASE_URL + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    # Absichtlich KEINE Auth-Header (API-Key/Sign) – nur ein einfacher GET.
    req = urllib.request.Request(url, method="GET", headers={"User-Agent": "btc-paper-bot/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except urllib.error.URLError as exc:
        raise KrakenError(f"Netzwerkfehler beim Abruf von {path}: {exc}") from exc
    if payload.get("error"):
        raise KrakenError(f"Kraken meldet Fehler: {payload['error']}")
    return payload["result"]


def pair_exists(pair: str) -> bool:
    try:
        result = _public_get("AssetPairs", {"pair": pair})
    except KrakenError:
        return False
    return bool(result)


def resolve_pair(preferred: str, fallback: str) -> str:
    """Gibt das bevorzugte Paar zurück, falls Kraken es kennt, sonst das Ausweichpaar."""
    if pair_exists(preferred):
        return preferred
    if pair_exists(fallback):
        return fallback
    raise KrakenError(f"Weder {preferred} noch {fallback} sind bei Kraken verfügbar.")


def fetch_ohlc(pair: str, interval_minutes: int, closed_only: bool = True) -> list[Candle]:
    """Holt bis zu 720 Kerzen. Die letzte Kerze ist bei Kraken noch nicht
    abgeschlossen; mit closed_only=True wird sie verworfen, damit die
    Strategie nur auf fertigen Kerzen entscheidet."""
    result = _public_get("OHLC", {"pair": pair, "interval": interval_minutes})
    rows = next(v for k, v in result.items() if k != "last")
    candles = [
        Candle(
            time=int(r[0]),
            open=float(r[1]),
            high=float(r[2]),
            low=float(r[3]),
            close=float(r[4]),
            volume=float(r[6]),
        )
        for r in rows
    ]
    if closed_only and candles:
        candles = candles[:-1]
    return candles


def quote_currency(pair: str) -> str:
    return "CHF" if pair.upper().endswith("CHF") else "USD" if pair.upper().endswith("USD") else pair[-3:].upper()
