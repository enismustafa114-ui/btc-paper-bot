# btc-paper-bot

Ein Bitcoin-Trading-Bot **zum Lernen**, der ausschließlich mit **Spielgeld (Paper Trading)** handelt.

> ⚠️ Der Bot platziert **keine echten Orders** und verwendet **keine API-Schlüssel**.
> Er liest nur öffentliche Kursdaten von Kraken. Technisch abgesichert:
> - `paperbot/kraken_public.py` lässt nur die öffentlichen Endpunkte `OHLC`, `AssetPairs`, `Time` und `Ticker` zu und sendet keine Auth-Header.
> - `config.toml` wird abgelehnt, sobald darin ein Feld wie `api_key` oder `secret` steht.
> - Tests prüfen, dass im Code kein privater Kraken-Endpunkt (`/0/private`) vorkommt.

## Voraussetzungen

Python **3.11 oder neuer**. Es werden keine zusätzlichen Pakete benötigt, nur die Standardbibliothek.

## Schnellstart

```bash
python main.py backtest   # Strategie auf den letzten ~720 Kerzen testen (bei 4h ca. 4 Monate)
python main.py run        # einen Durchlauf: neue 4h-Kerze prüfen, ggf. virtuell kaufen/verkaufen
python main.py status     # virtuellen Kontostand und Trades anzeigen
python main.py loop       # Dauerbetrieb, prüft alle 5 Minuten (Strg+C beendet)
python main.py reset      # Spielgeld-Konto zurücksetzen
```

Statt `loop` kannst du `run` auch per Cronjob oder Aufgabenplanung aufrufen, z. B. stündlich.
Pro abgeschlossener Kerze wird nur einmal gehandelt, mehrfaches Aufrufen schadet also nicht.

## Funktionsweise

1. **Kursdaten**: Abruf der Kerzen über die öffentliche Kraken-API (`/0/public/OHLC`), ohne Login.
   Bevorzugt `XBTCHF`. Ist das Paar nicht verfügbar, wird `XBTUSD` verwendet.
   Die letzte, noch offene Kerze wird verworfen: Der Bot entscheidet nur auf abgeschlossenen Kerzen.
2. **Strategie**: Kreuzung gleitender Durchschnitte (SMA 20 / SMA 50 auf 4h-Kerzen).
   - schneller SMA kreuzt den langsamen nach **oben** → **Kauf** (Golden Cross)
   - schneller SMA kreuzt den langsamen nach **unten** → **Verkauf** (Death Cross)
3. **Virtuelle Ausführung** zum Schlusskurs der Kerze, mit realistischen Kosten:
   - **Slippage** (Standard 0.05 %): Käufe werden etwas teurer, Verkäufe etwas billiger ausgeführt
   - **Gebühr** (Standard 0.26 %, Kraken-Taker-Gebühr) auf das Handelsvolumen, bei jedem Trade
   - Ein kompletter Kauf mit anschließendem Verkauf kostet so rund **0.6 %**
4. **Speichern**: Der Kontostand liegt in `data/state.json`, jeder Trade wird in `data/trades.csv` protokolliert.

## Konfiguration (`config.toml`)

| Einstellung | Standard | Bedeutung |
|---|---|---|
| `market.pair` / `fallback_pair` | XBTCHF / XBTUSD | Handelspaar |
| `market.interval_minutes` | 240 | Kerzenlänge (4h) |
| `strategy.fast_period` / `slow_period` | 20 / 50 | SMA-Perioden |
| `account.starting_capital` | 1000 | Startkapital (CHF) |
| `account.trade_fraction` | 1.0 | Anteil des Geldes pro Kauf |
| `costs.fee_percent` | 0.26 | Gebühr pro Trade in % |
| `costs.slippage_percent` | 0.05 | Slippage pro Trade in % |
| `bot.poll_seconds` | 300 | Abfrage-Intervall im `loop`-Modus |

Wenn du die Perioden oder das Paar änderst, solltest du `python main.py reset` ausführen,
damit das Konto sauber neu startet.

## Projektstruktur

```
main.py                   Kommandozeile
config.toml               Einstellungen
paperbot/kraken_public.py Öffentliche Kraken-API (nur lesen)
paperbot/strategy.py      SMA-Crossover-Strategie
paperbot/broker.py        Simulierter Broker (Gebühren, Slippage, Konto)
paperbot/backtest.py      Backtest mit Kennzahlen
paperbot/bot.py           Live-Paper-Trading-Durchlauf
paperbot/storage.py       Speichern des Kontos und Trade-Log
tests/                    Unit-Tests
```

## Tests

```bash
python -m unittest discover -s tests -t .
```

## Ideen zum Weiterlernen

- Andere Perioden im Backtest vergleichen und dabei auf Overfitting achten
- Stop-Loss oder einen Trendfilter (z. B. SMA 200) ergänzen
- Den Verlauf des Kontowerts als Chart plotten (z. B. mit matplotlib)

*Kein Finanzrat. Vergangene Ergebnisse im Backtest sagen nichts über die Zukunft aus.*
