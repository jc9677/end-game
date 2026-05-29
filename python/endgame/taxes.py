from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from .money import Money


@dataclass
class TaxBracket:
    rate: Decimal
    max: Money
    base: Money = field(default_factory=Money.zero)
    previous_max: Money = field(default_factory=Money.zero)

    def tax_for(self, taxable_income: Money) -> Money:
        taxable_above_previous = taxable_income.minus(self.previous_max)
        if taxable_above_previous.is_negative():
            taxable_above_previous = Money.zero()
        return self.base.plus(taxable_above_previous.times(self.rate))


class TaxBrackets:
    def __init__(self, brackets: list[TaxBracket] | None = None) -> None:
        self.brackets = brackets or []
        self._initialized = False

    def add(self, bracket: TaxBracket) -> None:
        self.brackets.append(bracket)
        self._initialized = False

    def initialize(self) -> None:
        if self._initialized:
            return
        base = Money.zero()
        previous_max = Money.zero()
        for bracket in self.brackets:
            bracket.previous_max = previous_max
            bracket.base = base
            width = bracket.max.minus(previous_max)
            base = base.plus(width.times(bracket.rate))
            previous_max = bracket.max
        self._initialized = True

    def tax_for(self, taxable_income: Money) -> Money:
        self.initialize()
        if taxable_income.is_negative() or taxable_income.is_zero():
            return Money.zero()
        result = Money.zero()
        for bracket in self.brackets:
            if taxable_income <= bracket.max:
                result = bracket.tax_for(taxable_income)
                break
        return result

    def lowest_rate(self) -> Decimal:
        self.initialize()
        return self.brackets[0].rate if self.brackets else Decimal("0")


@dataclass
class ProvincialTaxConfig:
    tax_brackets: TaxBrackets
    personal_amount: Money = field(default_factory=Money.zero)
    age_amount: Money = field(default_factory=Money.zero)
    age_amount_threshold: Money | None = None
    pension_income_max: Money = field(default_factory=Money.zero)
    dividend_gross_up_mult: Decimal = Decimal("0")
    low_income_basic: Money = field(default_factory=Money.zero)
    low_income_age: Money = field(default_factory=Money.zero)
    low_income_threshold: Money = field(default_factory=Money.zero)
    low_income_rate: Decimal = Decimal("0")

    def nonrefundable_credits(self, age: int, taxable_income: Money) -> Money:
        result = self.personal_amount
        if self.age_amount_threshold and taxable_income >= self.age_amount_threshold:
            result = result.plus(self.age_amount)
        return result

    def net_provincial_tax(self, taxable_income: Money, age: int) -> Money:
        tax = self.tax_brackets.tax_for(taxable_income)
        credits = self.nonrefundable_credits(age, taxable_income)
        reduction = credits.times(self.tax_brackets.lowest_rate())
        net = tax.minus(reduction)
        return net if net.amount >= 0 else Money.zero()


@dataclass
class FederalTaxConfig:
    personal_amount: Money = field(default_factory=Money.zero)
    personal_amount_additional: Money = field(default_factory=Money.zero)
    age_amount: Money = field(default_factory=Money.zero)
    age_amount_threshold: Money | None = None
    pension_income_max: Money = field(default_factory=Money.zero)
    tax_brackets: TaxBrackets = field(default_factory=TaxBrackets)
    rif_withholding_brackets: TaxBrackets = field(default_factory=TaxBrackets)
    standard_retirement_age: int = 65
    taxable_capital_gain_fraction: Decimal = Decimal("0.5")
    dividend_tax_credit_numer: int = 0
    dividend_tax_credit_denom: int = 1

    def nonrefundable_credits(self, age: int, taxable_income: Money) -> Money:
        result = self.personal_amount.plus(self.personal_amount_additional)
        if self.age_amount_threshold and taxable_income >= self.age_amount_threshold:
            result = result.plus(self.age_amount)
        return result.times(self.tax_brackets.lowest_rate())

    def dividend_tax_credit(self, dividend_income: Money) -> Money:
        if self.dividend_tax_credit_denom == 0:
            return Money.zero()
        grossed_up = dividend_income.times(1 + self.taxable_capital_gain_fraction)
        return grossed_up.minus(dividend_income).times(Decimal(self.dividend_tax_credit_numer) / Decimal(self.dividend_tax_credit_denom))


@dataclass
class FederalTaxReturn:
    year: int
    config: FederalTaxConfig
    provincial_config: ProvincialTaxConfig
    date_of_birth: str
    oas_income: Money = field(default_factory=Money.zero)
    gis_income: Money = field(default_factory=Money.zero)
    cpp_income: Money = field(default_factory=Money.zero)
    pension_income: Money = field(default_factory=Money.zero)
    employment_income: Money = field(default_factory=Money.zero)
    nra_dividend_income: Money = field(default_factory=Money.zero)
    nra_interest_income: Money = field(default_factory=Money.zero)
    rif_income: Money = field(default_factory=Money.zero)
    lif_income: Money = field(default_factory=Money.zero)
    installments: Money = field(default_factory=Money.zero)

    @property
    def net_income_before_adjustments(self) -> Money:
        return self.total_income()

    @property
    def net_income(self) -> Money:
        return self.total_income()

    @property
    def taxable_income(self) -> Money:
        return self.total_income()

    def total_income(self) -> Money:
        result = Money.zero()
        for amount in [
            self.employment_income,
            self.oas_income,
            self.cpp_income,
            self.pension_income,
            self.rif_income,
            self.lif_income,
            self.nra_dividend_income,
            self.nra_interest_income,
        ]:
            result = result.plus(amount)
        return result

    @property
    def federal_tax(self) -> Money:
        return self.config.tax_brackets.tax_for(self.taxable_income)

    @property
    def dividend_tax_credit(self) -> Money:
        return self.config.dividend_tax_credit(self.nra_dividend_income)

    @property
    def net_federal_tax(self) -> Money:
        credits = self.config.nonrefundable_credits(self.age, self.taxable_income)
        net = self.federal_tax.minus(credits).minus(self.dividend_tax_credit)
        return net if net.amount >= 0 else Money.zero()

    @property
    def net_provincial_tax(self) -> Money:
        return self.provincial_config.net_provincial_tax(self.taxable_income, self.age)

    @property
    def total_payable(self) -> Money:
        return self.net_federal_tax.plus(self.net_provincial_tax)

    @property
    def balance_owing(self) -> Money:
        result = self.total_payable.minus(self.installments)
        return result

    def add_installment(self, amount: Money) -> None:
        self.installments = self.installments.plus(amount)

    def add_employment_income(self, amount: Money) -> None:
        self.employment_income = self.employment_income.plus(amount)

    def add_oas_income(self, amount: Money) -> None:
        self.oas_income = self.oas_income.plus(amount)

    def add_gis_income(self, amount: Money) -> None:
        self.gis_income = self.gis_income.plus(amount)

    def add_cpp_income(self, amount: Money) -> None:
        self.cpp_income = self.cpp_income.plus(amount)

    def add_pension_income(self, amount: Money) -> None:
        self.pension_income = self.pension_income.plus(amount)

    def add_dividend_income(self, amount: Money) -> None:
        self.nra_dividend_income = self.nra_dividend_income.plus(amount)

    def add_interest_income(self, amount: Money) -> None:
        self.nra_interest_income = self.nra_interest_income.plus(amount)

    def add_rif_income(self, amount: Money) -> None:
        self.rif_income = self.rif_income.plus(amount)

    def add_lif_income(self, amount: Money) -> None:
        self.lif_income = self.lif_income.plus(amount)

    @property
    def age(self) -> int:
        if not self.date_of_birth:
            return 0
        year_of_birth = int(self.date_of_birth[:4])
        return self.year - year_of_birth


def parse_tax_brackets(data: dict[str, Any]) -> TaxBrackets:
    brackets = TaxBrackets()
    items = [(k, v) for k, v in data.items() if k != "__section__"]
    items.sort(key=lambda kv: float(str(kv[1]).replace('_', '').replace(',', '')))
    for rate_str, max_value in items:
        rate = Decimal(str(rate_str).strip().rstrip("%")) / Decimal("100")
        brackets.add(TaxBracket(rate=rate, max=Money(max_value)))
    return brackets


def build_federal_tax_config(raw: dict[str, Any]) -> FederalTaxConfig:
    tax_brackets = parse_tax_brackets(raw.get("tax-brackets", {}))
    rif_brackets = parse_tax_brackets(raw.get("rif-withholding-tax-brackets", {}))
    return FederalTaxConfig(
        personal_amount=Money(raw.get("personal-amount", 0)),
        personal_amount_additional=Money(raw.get("personal-amount-additional", 0)),
        age_amount=Money(raw.get("age-amount", 0)),
        age_amount_threshold=Money(raw.get("age-amount-threshold")) if raw.get("age-amount-threshold") else None,
        pension_income_max=Money(raw.get("pension-income-max", 0)),
        tax_brackets=tax_brackets,
        rif_withholding_brackets=rif_brackets,
        standard_retirement_age=int(raw.get("standard-retirement-age", 65)),
        taxable_capital_gain_fraction=Decimal(str(raw.get("taxable-capital-gain-fraction", 0.5)).rstrip("D")),
        dividend_tax_credit_numer=int(raw.get("dividend-tax-credit-numer", 0)),
        dividend_tax_credit_denom=int(raw.get("dividend-tax-credit-denom", 1)),
    )


def build_provincial_tax_config(raw: dict[str, Any]) -> ProvincialTaxConfig:
    return ProvincialTaxConfig(
        tax_brackets=parse_tax_brackets(raw.get("tax-brackets", {})),
        personal_amount=Money(raw.get("personal-amount", 0)),
        age_amount=Money(raw.get("age-amount", 0)),
        age_amount_threshold=Money(raw.get("age-amount-threshold")) if raw.get("age-amount-threshold") else None,
        pension_income_max=Money(raw.get("pension-income-max", 0)),
        dividend_gross_up_mult=Decimal(str(raw.get("dividend-gross-up-mult", 0))),
        low_income_basic=Money(raw.get("low-income-basic", 0)),
        low_income_age=Money(raw.get("low-income-age", 0)),
        low_income_threshold=Money(raw.get("low-income-threshold", 0)),
        low_income_rate=Decimal(str(raw.get("low-income-rate", 0)).rstrip("%")) / Decimal("100"),
    )
