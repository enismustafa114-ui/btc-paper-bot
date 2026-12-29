"""Simulierter Broker: verwaltet ein virtuelles Konto. Es gibt KEINE
Verbindung zu einer echten Börse – alle "Orders" existieren nur im Speicher
bzw. in der lokalen JSON-Datei.

Kostenmodell (realistisch angelehnt an Kraken):
- Slippage: Ein Kauf wird zu  Kurs * (1 + slippage)  ausgeführt,
            ein Verkauf zu    Kurs * (1 - slippage).
- Gebühr:   fee_rate * Handelsvolumen (in CHF/USD), bei jedem Kauf und Verkauf.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field


@dataclass
class Trade:
    time: int
    side: str  # "BUY" oder "SELL"
    market_price: float  # Schlusskurs der Kerze
    fill_price: float  # Ausführungskurs inkl. Slippage
    btc_amount: float
    notional: float  # btc_amount * fill_price
    fee: float
    cash_after: float
    btc_after: float


@dataclass
class PaperAccount:
    starting_capital: float
    cash: float
    btc: float = 0.0
    total_fees: float = 0.0
    trades: list[Trade] = field(default_factory=list)

    def equity(self, price: float) -> float:
        """Gesamtwert des Kontos: Geld + BTC zum aktuellen Kurs (ohne Verkaufskosten)."""
        return self.cash + self.btc * price

    def to_dict(self) -> dict:
        d = asdict(self)
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "PaperAccount":
        trades = [Trade(**t) for t in d.get("trades", [])]
        return cls(
            starting_capital=d["starting_capital"],
            cash=d["cash"],
            btc=d.get("btc", 0.0),
            total_fees=d.get("total_fees", 0.0),
            trades=trades,
        )


class PaperBroker:
    def __init__(self, account: PaperAccount, fee_rate: float, slippage_rate: float, trade_fraction: float = 1.0):
        if not 0 <= fee_rate < 0.1 or not 0 <= slippage_rate < 0.1:
            raise ValueError("Gebühr/Slippage unplausibel – bitte Prozentwerte in config.toml prüfen")
        if not 0 < trade_fraction <= 1:
            raise ValueError("trade_fraction muss zwischen 0 und 1 liegen")
        self.account = account
        self.fee_rate = fee_rate
        self.slippage_rate = slippage_rate
        self.trade_fraction = trade_fraction

    @property
    def in_position(self) -> bool:
        return self.account.btc > 1e-12

    def buy(self, price: float, time: int) -> Trade | None:
        acc = self.account
        budget = acc.cash * self.trade_fraction
        if budget <= 0.01:
            return None
        fill = price * (1 + self.slippage_rate)
        # Budget = Volumen + Gebühr  ->  Volumen = Budget / (1 + fee)
        notional = budget / (1 + self.fee_rate)
        fee = notional * self.fee_rate
        qty = notional / fill
        acc.cash -= notional + fee
        if abs(acc.cash) < 1e-9:  # Rundungsreste (z. B. -0.0000000001) entfernen
            acc.cash = 0.0
        acc.btc += qty
        acc.total_fees += fee
        trade = Trade(time, "BUY", price, fill, qty, notional, fee, acc.cash, acc.btc)
        acc.trades.append(trade)
        return trade

    def sell(self, price: float, time: int) -> Trade | None:
        acc = self.account
        if not self.in_position:
            return None
        fill = price * (1 - self.slippage_rate)
        qty = acc.btc
        notional = qty * fill
        fee = notional * self.fee_rate
        acc.cash += notional - fee
        acc.btc = 0.0
        acc.total_fees += fee
        trade = Trade(time, "SELL", price, fill, qty, notional, fee, acc.cash, acc.btc)
        acc.trades.append(trade)
        return trade
