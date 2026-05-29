from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from .money import Money


@dataclass
class BankAccount:
    cash: Money
    small_balance_limit: Money

    def withdraw(self, amount: Money) -> Money:
        if amount.is_negative():
            raise ValueError("Withdrawal amount must be positive")
        available = self.cash
        withdrawn = Money(min(available.amount, amount.amount))
        self.cash = self.cash - withdrawn
        return withdrawn

    def deposit(self, amount: Money) -> None:
        if amount.is_negative():
            raise ValueError("Deposit amount must be positive")
        self.cash = self.cash + amount

    def sweep_above(self, minimum: Money) -> Money:
        if self.cash <= minimum:
            return Money.zero()
        excess = self.cash - minimum
        self.cash = minimum
        return excess

    @classmethod
    def from_dict(cls, data: dict[str, any]) -> "BankAccount":
        return cls(
            cash=Money(data.get("cash", 0)),
            small_balance_limit=Money(data.get("small-balance-limit", 0)),
        )


@dataclass
class InvestmentAccount:
    name: str
    cash: Money
    stock_positions: dict[str, int] = field(default_factory=dict)
    stock_book_values: dict[str, Money] = field(default_factory=dict)
    convert_rsp_to_rif: str | None = None

    def withdraw(self, amount: Money) -> Money:
        if amount.is_negative():
            raise ValueError("Withdrawal amount must be positive")
        available = self.cash
        withdrawn = Money(min(available.amount, amount.amount))
        self.cash = self.cash - withdrawn
        return withdrawn

    def deposit(self, amount: Money) -> None:
        if amount.is_negative():
            raise ValueError("Deposit amount must be positive")
        self.cash = self.cash + amount

    @classmethod
    def from_dict(cls, name: str, data: dict[str, any]) -> "InvestmentAccount":
        stock_positions: dict[str, int] = {}
        raw_positions = data.get("stock-positions", {})
        if isinstance(raw_positions, dict) and "_items" in raw_positions:
            for item in raw_positions["_items"]:
                if len(item) >= 2:
                    quantity = int(item[0])
                    ticker = str(item[1])
                    stock_positions[ticker] = quantity

        stock_book_values: dict[str, Money] = {}
        raw_book_values = data.get("stock-book-values", {})
        if isinstance(raw_book_values, dict) and "_items" in raw_book_values:
            for item in raw_book_values["_items"]:
                if len(item) >= 2:
                    value = Money(item[0])
                    ticker = str(item[1])
                    stock_book_values[ticker] = value

        return cls(
            name=name,
            cash=Money(data.get("cash", 0)),
            stock_positions=stock_positions,
            stock_book_values=stock_book_values,
            convert_rsp_to_rif=data.get("convert-rsp-to-rif"),
        )
