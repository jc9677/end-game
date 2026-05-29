from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .accounts import BankAccount, InvestmentAccount
from .money import Money
from .yearly import TaxSummary


@dataclass
class Scenario:
    scenario_file: Path
    description: str = ""
    num_iterations: int = 1
    start_date: str = ""
    end_date: str = ""
    date_of_birth: str = ""
    annual_test_for_survival: bool = False
    sex: str = ""
    year_zero: dict[str, Any] = field(default_factory=dict)
    oas: dict[str, Any] = field(default_factory=dict)
    cpp: dict[str, Any] = field(default_factory=dict)
    federal_tax: dict[str, Any] = field(default_factory=dict)
    provincial_tax: dict[str, Any] = field(default_factory=dict)
    accounts: dict[str, Any] = field(default_factory=dict)
    transactions: list[dict[str, Any]] = field(default_factory=list)
    stocks: dict[str, Any] = field(default_factory=dict)
    stock_price_policy: dict[str, Any] = field(default_factory=dict)
    tfsa_room: dict[str, Any] = field(default_factory=dict)
    other: dict[str, Any] = field(default_factory=dict)
    raw_data: dict[str, Any] = field(default_factory=dict)
    account_objects: dict[str, Any] = field(default_factory=dict)
    stock_prices: dict[str, Any] = field(default_factory=dict)
    tfsa_room_remaining: Money | None = None
    tfsa_room_last_year: int | None = None

    # runtime state
    bank: BankAccount | None = None
    transaction_objects: list[object] = field(default_factory=list)
    yearly_cash_flows: dict[int, Any] = field(default_factory=dict)
    tax_returns: dict[int, Any] = field(default_factory=dict)
    last_year_tax_return: Any | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any], scenario_file: Path) -> "Scenario":
        if data.get("syntax-version") != "v1.0.0":
            raise ValueError("Unsupported syntax-version: {}".format(data.get("syntax-version")))

        scenario = cls(
            scenario_file=scenario_file,
            description=data.get("description", ""),
            num_iterations=int(data.get("number-of-iterations", 1)),
            start_date=data.get("simulation-start-date", ""),
            end_date=data.get("simulation-end-date", ""),
            date_of_birth=data.get("date-of-birth", ""),
            annual_test_for_survival=bool(data.get("annual-test-for-survival", False)),
            sex=data.get("sex", ""),
            year_zero=data.get("year-zero-amounts", {}),
            oas=data.get("oas", {}),
            cpp=data.get("cpp", {}),
            federal_tax=data.get("federal-tax", {}),
            provincial_tax=data.get("provincial-tax", {}),
            accounts=data.get("accounts", {}),
            transactions=data.get("transactions", []),
            stocks=data.get("stocks", {}),
            stock_price_policy=data.get("stock-price-policy", {}),
            tfsa_room=data.get("tfsa-room", {}),
            other={k: v for k, v in data.items() if k not in {
                "syntax-version",
                "description",
                "number-of-iterations",
                "simulation-start-date",
                "simulation-end-date",
                "date-of-birth",
                "annual-test-for-survival",
                "sex",
                "year-zero-amounts",
                "oas",
                "federal-tax",
                "provincial-tax",
                "accounts",
                "transactions",
                "stocks",
                "stock-price-policy",
                "tfsa-room",
            }},
            raw_data=data,
        )

        scenario.bank = BankAccount.from_dict(scenario.accounts.get("bank", {}))
        scenario.account_objects["bank"] = scenario.bank
        for account_name, account_data in scenario.accounts.items():
            if account_name == "__section__":
                continue
            normalized = account_name.lower()
            if normalized == "bank":
                continue
            if not isinstance(account_data, dict):
                continue
            scenario.account_objects[normalized] = InvestmentAccount.from_dict(normalized, account_data)

        scenario.stock_prices = {
            ticker: Money(stock_data.get("price", 0))
            for ticker, stock_data in scenario.stocks.items()
            if isinstance(stock_data, dict)
        }
        scenario.tfsa_room_remaining = Money(scenario.tfsa_room.get("initial-room", 0))
        if scenario.start_date:
            scenario.tfsa_room_last_year = int(scenario.start_date[:4]) - 1

        return scenario
