from __future__ import annotations

from pathlib import Path
from typing import Any

import duckdb

from .models import Scenario
from .yearly import CashFlow, TaxSummary


class DuckDBStore:
    def __init__(self, path: Path):
        self.path = path
        self.conn = duckdb.connect(str(path))
        self._create_schema()

    def _create_schema(self) -> None:
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS scenario (
                scenario_file TEXT PRIMARY KEY,
                description TEXT,
                num_iterations INTEGER,
                start_date TEXT,
                end_date TEXT,
                date_of_birth TEXT,
                annual_test_for_survival BOOLEAN,
                sex TEXT
            )
            """
        )
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS scenario_meta (
                scenario_file TEXT,
                section TEXT,
                key TEXT,
                value TEXT,
                PRIMARY KEY (scenario_file, section, key)
            )
            """
        )
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS yearly_cash_flow (
                scenario_file TEXT,
                year INTEGER,
                cpp DECIMAL,
                oas DECIMAL,
                gis DECIMAL,
                pension DECIMAL,
                dividends DECIMAL,
                liquidation_proceeds DECIMAL,
                interest DECIMAL,
                cash_swept DECIMAL,
                total_cash_flow DECIMAL,
                PRIMARY KEY (scenario_file, year)
            )
            """
        )
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS yearly_tax_summary (
                scenario_file TEXT,
                year INTEGER,
                taxable_income DECIMAL,
                federal_tax DECIMAL,
                provincial_tax DECIMAL,
                tax_payable DECIMAL,
                dividend_tax_credit DECIMAL,
                installments DECIMAL,
                balance_owing DECIMAL,
                net_income DECIMAL,
                net_income_before_adjustments DECIMAL,
                oas DECIMAL,
                employment_income DECIMAL,
                rif_lif_income DECIMAL,
                PRIMARY KEY (scenario_file, year)
            )
            """
        )

    def save_scenario(self, scenario: Scenario) -> None:
        self.conn.execute(
            "INSERT OR REPLACE INTO scenario VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            [
                str(scenario.scenario_file),
                scenario.description,
                scenario.num_iterations,
                scenario.start_date,
                scenario.end_date,
                scenario.date_of_birth,
                scenario.annual_test_for_survival,
                scenario.sex,
            ],
        )
        self._save_meta("year_zero", scenario.year_zero)
        self._save_meta("oas", scenario.oas)
        self._save_meta("federal_tax", scenario.federal_tax)
        self._save_meta("provincial_tax", scenario.provincial_tax)
        self._save_meta("accounts", scenario.accounts)

    def save_yearly_result(self, scenario: Scenario, year: int, cash_flow: CashFlow, tax_summary: TaxSummary) -> None:
        self.conn.execute(
            "INSERT OR REPLACE INTO yearly_cash_flow VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                str(scenario.scenario_file),
                year,
                cash_flow.cpp.amount,
                cash_flow.oas.amount,
                cash_flow.gis.amount,
                cash_flow.pension.amount,
                cash_flow.dividends.amount,
                cash_flow.liquidation_proceeds.amount,
                cash_flow.interest.amount,
                cash_flow.cash_swept.amount,
                cash_flow.total_cash_flow().amount,
            ],
        )
        self.conn.execute(
            "INSERT OR REPLACE INTO yearly_tax_summary VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                str(scenario.scenario_file),
                year,
                tax_summary.taxable_income.amount,
                tax_summary.federal_tax.amount,
                tax_summary.provincial_tax.amount,
                tax_summary.tax_payable.amount,
                tax_summary.dividend_tax_credit.amount,
                tax_summary.installments.amount,
                tax_summary.balance_owing.amount,
                tax_summary.net_income.amount,
                tax_summary.net_income_before_adjustments.amount,
                tax_summary.oas.amount,
                tax_summary.employment_income.amount,
                tax_summary.rif_lif_income.amount,
            ],
        )

    def _save_meta(self, section: str, data: dict[str, Any]) -> None:
        if not data:
            return
        rows = []
        for key, value in data.items():
            rows.append((str(self.path), section, key, str(value)))
        self.conn.executemany(
            "INSERT OR REPLACE INTO scenario_meta VALUES (?, ?, ?, ?)", rows
        )

    def close(self) -> None:
        self.conn.close()
