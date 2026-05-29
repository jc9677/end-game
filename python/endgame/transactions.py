from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date
from decimal import Decimal
import re
from typing import Any

from .accounts import BankAccount, InvestmentAccount
from .money import Money
from .transaction_dates import TransactionDates
from .models import Scenario
from .yearly import CashFlow


class Transaction(ABC):
    def __init__(self, when: str) -> None:
        self.when = TransactionDates(when)

    def execute(self, current_date: date, scenario: Scenario, cash_flow: CashFlow) -> None:
        if self.when.matches(current_date):
            self.apply(current_date, scenario, cash_flow)

    @abstractmethod
    def apply(self, current_date: date, scenario: Scenario, cash_flow: CashFlow) -> None:
        pass


class BankDepositWithdrawal(Transaction):
    def __init__(self, deposit: Money | None, withdrawal: Money | None, when: str) -> None:
        super().__init__(when)
        self.deposit = deposit
        self.withdrawal = withdrawal

    def apply(self, current_date: date, scenario: Scenario, cash_flow: CashFlow) -> None:
        bank: BankAccount = scenario.bank
        if self.deposit is not None:
            bank.deposit(self.deposit)
        elif self.withdrawal is not None:
            bank.withdraw(self.withdrawal)
            cash_flow.liquidation_proceeds = cash_flow.liquidation_proceeds.minus(self.withdrawal)


class SpendBankBalanceAbove(Transaction):
    def __init__(self, amount: Money, when: str) -> None:
        super().__init__(when)
        self.minimum = amount

    def apply(self, current_date: date, scenario: Scenario, cash_flow: CashFlow) -> None:
        bank: BankAccount = scenario.bank
        withdrawn = bank.sweep_above(self.minimum)
        cash_flow.liquidation_proceeds = cash_flow.liquidation_proceeds.minus(withdrawn)


class SmallPaycheck(Transaction):
    def __init__(self, amount: Money, when: str) -> None:
        super().__init__(when)
        self.amount = amount

    def apply(self, current_date: date, scenario: Scenario, cash_flow: CashFlow) -> None:
        bank: BankAccount = scenario.bank
        bank.deposit(self.amount)
        scenario.tax_returns[current_date.year].add_employment_income(self.amount)


class AnnuityPayment(Transaction):
    def __init__(self, amount: Money, when: str) -> None:
        super().__init__(when)
        self.amount = amount

    def apply(self, current_date: date, scenario: Scenario, cash_flow: CashFlow) -> None:
        bank: BankAccount = scenario.bank
        bank.deposit(self.amount)
        scenario.tax_returns[current_date.year].add_pension_income(self.amount)
        cash_flow.pension = cash_flow.pension.plus(self.amount)


class MoveCash(Transaction):
    def __init__(self, from_account: str, to_account: str, amount: Money | None, when: str) -> None:
        pattern = f"from {from_account} to {to_account}"
        super().__init__(when)
        self.from_account = from_account
        self.to_account = to_account
        self.amount = amount

    def apply(self, current_date: date, scenario: Scenario, cash_flow: CashFlow) -> None:
        from_acct = self._resolve_account(self.from_account, scenario)
        to_acct = self._resolve_account(self.to_account, scenario)
        if self.amount is None:
            gross_amount = from_acct.cash
        else:
            gross_amount = self.amount
        withdrawn = from_acct.withdraw(gross_amount)
        to_acct.deposit(withdrawn)
        if to_acct is scenario.bank:
            cash_flow.cash_swept = cash_flow.cash_swept.plus(withdrawn)

    def _resolve_account(self, name: str, scenario: Scenario) -> BankAccount | InvestmentAccount:
        normalized = name.strip().lower()
        account = scenario.account_objects.get(normalized)
        if account is None:
            raise ValueError(f"Unsupported account for move-cash: {name}")
        return account


class StockPricePolicy(Transaction):
    def __init__(self, config: dict[str, Any]) -> None:
        when = config.get("on", "")
        super().__init__(when)
        self.fixed = float(config.get("fixed", 0)) if config.get("fixed") is not None else 0.0

    def apply(self, current_date: date, scenario: Scenario, cash_flow: CashFlow) -> None:
        for symbol, price in scenario.stock_prices.items():
            scenario.stock_prices[symbol] = price.times(1 + self.fixed)


class DividendPayment(Transaction):
    def __init__(self, account_name: str, ticker: str, base_amount: float, growth: float, when: str, start_year: int) -> None:
        super().__init__(when)
        self.account_name = account_name
        self.ticker = ticker
        self.base_amount = base_amount
        self.growth = growth
        self.start_year = start_year

    def apply(self, current_date: date, scenario: Scenario, cash_flow: CashFlow) -> None:
        account = scenario.account_objects.get(self.account_name)
        if account is None or not isinstance(account, InvestmentAccount):
            return
        account_ticker = self.ticker if self.ticker in account.stock_positions else self.ticker.upper()
        quantity = account.stock_positions.get(account_ticker, 0)
        if quantity <= 0:
            return
        year_index = max(0, current_date.year - self.start_year)
        amount_per_share = Money(self.base_amount * ((1 + self.growth) ** year_index))
        total = amount_per_share.times(quantity)
        if total.is_zero():
            return
        account.deposit(total)
        scenario.tax_returns[current_date.year].add_dividend_income(total)
        cash_flow.dividends = cash_flow.dividends.plus(total)


class SellStock(Transaction):
    def __init__(self, account_name: str, quantity: int, ticker: str, when: str) -> None:
        super().__init__(when)
        self.account_name = account_name.lower()
        self.quantity = quantity
        self.ticker = ticker

    def apply(self, current_date: date, scenario: Scenario, cash_flow: CashFlow) -> None:
        account = scenario.account_objects.get(self.account_name)
        if not isinstance(account, InvestmentAccount):
            return
        shares_available = account.stock_positions.get(self.ticker, 0)
        if shares_available <= 0:
            return
        shares_to_sell = min(self.quantity, shares_available)
        price = scenario.stock_prices.get(self.ticker, Money(0))
        proceeds = price.times(shares_to_sell)
        account.stock_positions[self.ticker] = shares_available - shares_to_sell
        account.deposit(proceeds)


class BuyGIC(Transaction):
    def __init__(self, account_name: str, amount: Money, when: str) -> None:
        super().__init__(when)
        self.account_name = account_name.lower()
        self.amount = amount

    def apply(self, current_date: date, scenario: Scenario, cash_flow: CashFlow) -> None:
        account = scenario.account_objects.get(self.account_name)
        if account is None:
            return
        account.withdraw(self.amount)


class SellPercentageTransaction(Transaction):
    def __init__(self, percentage: float, account_sequence: list[str], stock_sequence: list[str], when: str) -> None:
        super().__init__(when)
        self.percentage = percentage
        self.account_sequence = [name.lower() for name in account_sequence]
        self.stock_sequence = [stock.lower() for stock in stock_sequence]

    def apply(self, current_date: date, scenario: Scenario, cash_flow: CashFlow) -> None:
        for account_name in self.account_sequence:
            account = scenario.account_objects.get(account_name)
            if not isinstance(account, InvestmentAccount):
                continue
            for ticker in self.stock_sequence:
                normalized_ticker = ticker if ticker in account.stock_positions else ticker.upper()
                quantity = account.stock_positions.get(normalized_ticker, 0)
                shares_to_sell = int(quantity * self.percentage)
                if shares_to_sell <= 0:
                    continue
                price = scenario.stock_prices.get(normalized_ticker, scenario.stock_prices.get(ticker, Money(0)))
                proceeds = price.times(shares_to_sell)
                account.stock_positions[normalized_ticker] = quantity - shares_to_sell
                account.deposit(proceeds)


class AnnualTfsaTopUp(Transaction):
    def __init__(self, account_sequence: list[str], when: str) -> None:
        super().__init__(when)
        self.account_sequence = [name.lower() for name in account_sequence]

    def apply(self, current_date: date, scenario: Scenario, cash_flow: CashFlow) -> None:
        if scenario.tfsa_room_remaining is None:
            return
        current_year = current_date.year
        if scenario.tfsa_room_last_year is None or current_year > scenario.tfsa_room_last_year:
            scenario.tfsa_room_remaining = scenario.tfsa_room_remaining.plus(Money(scenario.tfsa_room.get("yearly-limit", 0)))
            scenario.tfsa_room_last_year = current_year

        tfsa = scenario.account_objects.get("tfsa")
        if tfsa is None:
            return

        amount_to_move = Money(0)
        for account_name in self.account_sequence:
            if scenario.tfsa_room_remaining.is_zero():
                break
            account = scenario.account_objects.get(account_name)
            if account is None:
                continue
            available = account.cash
            amount = Money(min(available.amount, scenario.tfsa_room_remaining.amount))
            if amount.is_positive():
                withdrawn = account.withdraw(amount)
                tfsa.deposit(withdrawn)
                amount_to_move = amount_to_move.plus(withdrawn)
                scenario.tfsa_room_remaining = scenario.tfsa_room_remaining.minus(withdrawn)

        cash_flow.cash_swept = cash_flow.cash_swept.plus(amount_to_move)


class PayTaxes(Transaction):
    def __init__(self, when: str) -> None:
        super().__init__(when)

    def apply(self, current_date: date, scenario: Scenario, cash_flow: CashFlow) -> None:
        tax_return = scenario.tax_returns[current_date.year]
        owed = tax_return.balance_owing
        bank: BankAccount = scenario.bank
        if owed.is_positive():
            bank.withdraw(owed)
        elif owed.is_negative():
            bank.deposit(Money(-owed.amount))
        # paying taxes does not affect cash flow totals here


class OasPayment(Transaction):
    def __init__(self, config: dict[str, Any], scenario: Scenario) -> None:
        start_month = config.get("start-month")
        payment_day = int(config.get("payment-day", 1))
        when = f"*-{payment_day:02d} | {start_month}.."
        super().__init__(when)
        self.monthly_amount_at_65 = Money(config.get("monthly-amount-at-65", 0))
        self.claim_start_month = start_month
        self.monthly_reward = Decimal(str(config.get("monthly-reward", 0)))
        self.boost_age = int(config.get("boost-age", 0))
        self.boost_percent = Decimal(str(config.get("boost-percent", 0)))
        self.clawback_threshold = Money(config.get("clawback-threshold", 0))
        self.clawback_percent = Decimal(str(config.get("clawback-percent", 0)))
        self.start_win_begin = int(config.get("start-window-begin", 65))
        self.start_win_end = int(config.get("start-window-end", 70))
        self.gis_exemption = Money(config.get("gis-employment-exemption", 0))
        self.date_of_birth = scenario.date_of_birth
        self.scenario = scenario

    def apply(self, current_date: date, scenario: Scenario, cash_flow: CashFlow) -> None:
        bank = scenario.bank
        tax_return = scenario.tax_returns[current_date.year]
        oas_amount = self.monthly_amount(current_date)
        gis_amount = self.monthly_gis_amount(scenario)
        total_amount = oas_amount.plus(gis_amount)
        bank.deposit(total_amount)
        tax_return.add_oas_income(oas_amount)
        cash_flow.oas = cash_flow.oas.plus(oas_amount)
        if gis_amount.is_positive():
            tax_return.add_gis_income(gis_amount)
            cash_flow.gis = cash_flow.gis.plus(gis_amount)

    def monthly_amount(self, current_date: date) -> Money:
        base = self.monthly_amount_at_65
        months_delayed = self._months_delayed()
        if months_delayed > 0:
            base = base.plus(base.times(self.monthly_reward * months_delayed))
        if self.age_at_date(current_date) >= self.boost_age:
            base = base.times(1 + self.boost_percent)
        clawback = self._clawback_per_month(current_date, self.scenario)
        amount = base.minus(clawback)
        return amount if amount.is_positive() else Money.zero()

    def age_at_date(self, current_date: date) -> int:
        birth_year = int(self.date_of_birth[:4])
        return current_date.year - birth_year

    def _months_delayed(self) -> int:
        start_year, start_month = map(int, self.claim_start_month.split("-"))
        planned_start = date(start_year, start_month, 1)
        age_65_year = int(self.date_of_birth[:4]) + 65
        age_65_month = int(self.date_of_birth[5:7])
        first_payment_month = date(age_65_year, age_65_month, 1)
        delayed = (planned_start.year - first_payment_month.year) * 12 + (planned_start.month - first_payment_month.month)
        return max(0, delayed)

    def _clawback_per_month(self, current_date: date, scenario: Scenario) -> Money:
        last_year = scenario.last_year_tax_return if scenario.last_year_tax_return else scenario.year_zero
        last_income = Money(last_year["net-income-before-adjustments"] if isinstance(last_year, dict) else last_year.net_income_before_adjustments)
        excess = last_income.minus(self.clawback_threshold)
        if excess.is_positive():
            return excess.times(self.clawback_percent).div_by_int(12)
        return Money.zero()

    def monthly_gis_amount(self, scenario: Scenario) -> Money:
        last_year = scenario.last_year_tax_return if scenario.last_year_tax_return else scenario.year_zero
        income = Money(last_year["net-income"] if isinstance(last_year, dict) else last_year.net_income)
        excess = income.minus(self.gis_exemption)
        if excess.is_negative():
            return Money(200)
        return Money.zero()


class CppPayment(Transaction):
    def __init__(self, config: dict[str, Any], scenario: Scenario) -> None:
        start_month = config.get("start-month")
        payment_day = int(config.get("payment-day", 1))
        when = f"*-{payment_day:02d} | {start_month}.."
        super().__init__(when)
        self.monthly_amount_at_65 = Money(config.get("monthly-amount-at-65", 0))
        self.claim_start_month = start_month
        self.monthly_reward = Decimal(str(config.get("monthly-reward", 0)))
        self.monthly_penalty = Decimal(str(config.get("monthly-penalty", 0)))
        self.date_of_birth = scenario.date_of_birth

    def apply(self, current_date: date, scenario: Scenario, cash_flow: CashFlow) -> None:
        bank = scenario.bank
        amount = self.monthly_amount(current_date)
        bank.deposit(amount)
        scenario.tax_returns[current_date.year].add_cpp_income(amount)
        cash_flow.cash_swept = cash_flow.cash_swept.plus(amount)

    def monthly_amount(self, current_date: date) -> Money:
        amount = self.monthly_amount_at_65
        delay = self._months_delayed()
        if delay > 0:
            amount = amount.plus(amount.times(self.monthly_reward * delay))
        if delay < 0:
            amount = amount.minus(amount.times(abs(self.monthly_penalty) * abs(delay)))
        return amount if amount.is_positive() else Money.zero()

    def _months_delayed(self) -> int:
        start_year, start_month = map(int, self.claim_start_month.split("-"))
        planned_start = date(start_year, start_month, 1)
        age_65_year = int(self.date_of_birth[:4]) + 65
        age_65_month = int(self.date_of_birth[5:7])
        first_payment_month = date(age_65_year, age_65_month, 1)
        return (planned_start.year - first_payment_month.year) * 12 + (planned_start.month - first_payment_month.month)


TRANSACTION_REGISTRY: dict[str, Any] = {
    "bank-withdrawal": lambda raw: BankDepositWithdrawal(None, Money(raw.get("amount_or_label", 0)), raw.get("when", "")),
    "bank-deposit": lambda raw: BankDepositWithdrawal(Money(raw.get("amount_or_label", 0)), None, raw.get("when", "")),
    "spend-bank-balance-above": lambda raw: SpendBankBalanceAbove(Money(raw.get("amount_or_label", 0)), raw.get("when", "")),
    "small-paycheck": lambda raw: SmallPaycheck(Money(raw.get("amount_or_label", 0)), raw.get("when", "")),
    "annuity-payment": lambda raw: AnnuityPayment(Money(raw.get("amount_or_label", 0)), raw.get("when", "")),
    "sell-stock": lambda raw: _parse_sell_stock(raw),
    "buy-gic": lambda raw: _parse_buy_gic(raw),
    "sell": lambda raw: _parse_sell_percentage(raw),
}


def _parse_move_cash(raw: dict[str, Any]) -> MoveCash:
    text = raw.get("amount_or_label", "")
    match = re.match(r"from\s+(\w+)\s+to\s+(\w+)", text)
    if not match:
        raise ValueError(f"Invalid move-cash definition: {text}")
    return MoveCash(match.group(1), match.group(2), None, raw.get("when", ""))


def _parse_sell_stock(raw: dict[str, Any]) -> SellStock:
    text = str(raw.get("amount_or_label", ""))
    match = re.match(r"(\w+)\s+(\d+)\s+shares\s+\"([^\"]+)\"", text)
    if not match:
        raise ValueError(f"Invalid sell-stock format: {text}")
    account_name = match.group(1)
    quantity = int(match.group(2))
    ticker = match.group(3)
    return SellStock(account_name, quantity, ticker, raw.get("when", ""))


def _parse_buy_gic(raw: dict[str, Any]) -> BuyGIC:
    text = str(raw.get("amount_or_label", ""))
    match = re.match(r"(\w+)\s+\"[^\"]+\"\s+([0-9.]+)\s+.*", text)
    if not match:
        raise ValueError(f"Invalid buy-gic format: {text}")
    account_name = match.group(1)
    amount = Money(match.group(2))
    return BuyGIC(account_name, amount, raw.get("when", ""))


def _parse_sell_percentage(raw: dict[str, Any]) -> SellPercentageTransaction:
    percentage_raw = raw.get("amount_or_label", 0)
    percentage = float(str(percentage_raw).strip().rstrip("%")) / 100.0 if isinstance(percentage_raw, str) else float(percentage_raw)
    account_sequence = raw.get("account-sequence", [])
    if isinstance(account_sequence, str):
        account_sequence = [item.strip() for item in account_sequence.split(",") if item.strip()]
    stock_sequence = raw.get("stock-sequence", [])
    if isinstance(stock_sequence, str):
        stock_sequence = [item.strip() for item in stock_sequence.split(",") if item.strip()]
    return SellPercentageTransaction(percentage, account_sequence, stock_sequence, raw.get("when", ""))


def _flatten_transaction_defs(defs: Any, inherited: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    if inherited is None:
        inherited = {}
    if isinstance(defs, list):
        result: list[dict[str, Any]] = []
        for item in defs:
            result.extend(_flatten_transaction_defs(item, inherited))
        return result
    if isinstance(defs, dict):
        result: list[dict[str, Any]] = []
        inherited_values = {**inherited}
        for key, value in defs.items():
            if key not in {"type", "transactions", "_items", "__section__"}:
                inherited_values[key] = value
        if "type" in defs:
            combined = {**inherited_values, **defs}
            result.append(combined)
        for value in defs.values():
            result.extend(_flatten_transaction_defs(value, inherited_values))
        return result
    return []


def build_transactions(scenario: Scenario) -> list[Transaction]:
    transactions: list[Transaction] = []
    if scenario.oas:
        transactions.append(OasPayment(scenario.oas, scenario))
    if scenario.cpp:
        transactions.append(CppPayment(scenario.cpp, scenario))

    if scenario.stock_price_policy:
        transactions.append(StockPricePolicy(scenario.stock_price_policy))

    if isinstance(scenario.raw_data, dict):
        defs = _flatten_transaction_defs(scenario.raw_data)
    else:
        defs = _flatten_transaction_defs(scenario.transactions)

    for raw in defs:
        tx_type = raw.get("type")
        if not tx_type:
            continue
        if tx_type == "move-cash":
            transactions.append(_parse_move_cash(raw))
            continue
        constructor = TRANSACTION_REGISTRY.get(tx_type)
        if constructor is None:
            raise ValueError(f"Unsupported transaction type: {tx_type}")
        transactions.append(constructor(raw))

    if scenario.stocks and scenario.account_objects:
        start_year = int(scenario.start_date[:4]) if scenario.start_date else 0
        for account_name, account in scenario.account_objects.items():
            if not isinstance(account, InvestmentAccount):
                continue
            for ticker, quantity in account.stock_positions.items():
                stock_def = scenario.stocks.get(ticker)
                if isinstance(stock_def, dict):
                    dividend_def = stock_def.get("dividend", {})
                    if isinstance(dividend_def, dict):
                        when = dividend_def.get("on", "")
                        amount = float(dividend_def.get("amount", 0))
                        growth = float(dividend_def.get("growth", 0))
                        if when and amount:
                            transactions.append(DividendPayment(account_name, ticker, amount, growth, when, start_year))

    annual_top_up = scenario.other.get("annual-tfsa-top-up")
    if isinstance(annual_top_up, dict):
        account_sequence = annual_top_up.get("account-sequence", [])
        if isinstance(account_sequence, str):
            account_sequence = [item.strip() for item in account_sequence.split(",") if item.strip()]
        if account_sequence:
            when = annual_top_up.get("on", "")
            transactions.append(AnnualTfsaTopUp(account_sequence, when))

    transactions.append(PayTaxes("*-12-31"))
    return transactions
