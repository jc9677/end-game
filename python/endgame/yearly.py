from __future__ import annotations

from dataclasses import dataclass, field

from .money import Money


@dataclass
class CashFlow:
    cpp: Money = field(default_factory=Money.zero)
    oas: Money = field(default_factory=Money.zero)
    gis: Money = field(default_factory=Money.zero)
    pension: Money = field(default_factory=Money.zero)
    dividends: Money = field(default_factory=Money.zero)
    liquidation_proceeds: Money = field(default_factory=Money.zero)
    interest: Money = field(default_factory=Money.zero)
    cash_swept: Money = field(default_factory=Money.zero)

    def total_cash_flow(self) -> Money:
        return (
            self.cpp
            + self.oas
            + self.gis
            + self.pension
            + self.dividends
            + self.liquidation_proceeds
            + self.interest
        )


@dataclass
class TaxSummary:
    year: int
    taxable_income: Money = field(default_factory=Money.zero)
    federal_tax: Money = field(default_factory=Money.zero)
    provincial_tax: Money = field(default_factory=Money.zero)
    tax_payable: Money = field(default_factory=Money.zero)
    dividend_tax_credit: Money = field(default_factory=Money.zero)
    installments: Money = field(default_factory=Money.zero)
    balance_owing: Money = field(default_factory=Money.zero)
    net_income: Money = field(default_factory=Money.zero)
    net_income_before_adjustments: Money = field(default_factory=Money.zero)
    oas: Money = field(default_factory=Money.zero)
    employment_income: Money = field(default_factory=Money.zero)
    rif_lif_income: Money = field(default_factory=Money.zero)
