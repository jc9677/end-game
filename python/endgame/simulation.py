from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
import sys

from .models import Scenario
from .parser import parse_scenario_file
from .persistence import DuckDBStore
from .taxes import FederalTaxReturn, build_federal_tax_config, build_provincial_tax_config
from .transactions import build_transactions
from .yearly import CashFlow, TaxSummary


class Simulation:
    def __init__(self, scenario_path: Path, output_path: Path | None = None):
        self.scenario_path = scenario_path
        self.output_path = output_path or scenario_path.with_suffix(".duckdb")
        self.scenario: Scenario | None = None
        self.history: dict[int, tuple[CashFlow, TaxSummary]] = {}

    def run(self) -> None:
        self.scenario = self._load_scenario()
        assert self.scenario is not None
        self._initialize_tax_returns()
        self.scenario.transaction_objects = build_transactions(self.scenario)

        store = DuckDBStore(self.output_path)
        try:
            store.save_scenario(self.scenario)
            self._execute_simulation(store)
        finally:
            store.close()
        print(f"Saved scenario and yearly results to {self.output_path}")

    def _load_scenario(self) -> Scenario:
        if not self.scenario_path.exists():
            raise FileNotFoundError(f"Scenario file does not exist: {self.scenario_path}")
        parsed = parse_scenario_file(self.scenario_path)
        return Scenario.from_dict(parsed, self.scenario_path)

    def _initialize_tax_returns(self) -> None:
        assert self.scenario is not None
        start_year = int(self.scenario.start_date[:4])
        end_year = int(self.scenario.end_date[:4])
        federal_config = build_federal_tax_config(self.scenario.federal_tax)
        provincial_config = build_provincial_tax_config(self.scenario.provincial_tax)
        for year in range(start_year, end_year + 1):
            self.scenario.tax_returns[year] = FederalTaxReturn(
                year=year,
                config=federal_config,
                provincial_config=provincial_config,
                date_of_birth=self.scenario.date_of_birth,
            )
        self.scenario.last_year_tax_return = None

    def _execute_simulation(self, store: DuckDBStore) -> None:
        assert self.scenario is not None
        start_date = date.fromisoformat(self.scenario.start_date)
        end_date = date.fromisoformat(self.scenario.end_date)
        current_date = start_date

        current_cash_flow = CashFlow()
        while current_date <= end_date:
            if current_date.month == 1 and current_date.day == 1 and current_date != start_date:
                current_cash_flow = CashFlow()

            for transaction in self.scenario.transaction_objects:
                transaction.execute(current_date, self.scenario, current_cash_flow)

            if current_date.month == 12 and current_date.day == 31:
                self._end_year(current_date.year, current_cash_flow, store)

            current_date += timedelta(days=1)

    def _end_year(self, year: int, cash_flow: CashFlow, store: DuckDBStore) -> None:
        assert self.scenario is not None
        federal_return = self.scenario.tax_returns[year]
        self.scenario.last_year_tax_return = federal_return
        tax_summary = self._snapshot_tax_summary(federal_return)
        self.history[year] = (cash_flow, tax_summary)
        store.save_yearly_result(self.scenario, year, cash_flow, tax_summary)

    def _snapshot_tax_summary(self, federal_return: FederalTaxReturn) -> TaxSummary:
        return TaxSummary(
            year=federal_return.year,
            taxable_income=federal_return.taxable_income,
            federal_tax=federal_return.net_federal_tax,
            provincial_tax=federal_return.net_provincial_tax,
            tax_payable=federal_return.total_payable,
            dividend_tax_credit=federal_return.dividend_tax_credit,
            installments=federal_return.installments,
            balance_owing=federal_return.balance_owing,
            net_income=federal_return.net_income,
            net_income_before_adjustments=federal_return.net_income_before_adjustments,
            oas=federal_return.oas_income,
            employment_income=federal_return.employment_income,
            rif_lif_income=federal_return.rif_income.plus(federal_return.lif_income),
        )
