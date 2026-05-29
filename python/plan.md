## Plan: Python DuckDB Port

TL;DR: Create a new branch `python-duckdb-port`, build a standalone Python rewrite of the Java simulator, preserve current scenario syntax and behavior, and use DuckDB as the primary output storage.

**Steps**
1. Create a new Git branch from `master`: `python-duckdb-port`.
2. Create a new Python project folder (suggest `python/`) to avoid touching the Java source tree.
3. Scaffold Python project basics: `requirements.txt`, `pyproject.toml` or `setup.cfg`, `README`, and a `tests/` folder.
4. Port the scenario input format by implementing a Python parser for the custom scenario syntax used by `scenario/*.ini`.
5. Port the core model objects and simulation engine from `RunSimulation`, `Scenario`, and related classes:
   - accounts, bank, TFSA, RIF, LIF, NRA
   - tax rules, entitlements, survival/mortality logic, stock price policies, transactions
   - daily/yearly iteration and Monte Carlo support
6. Design DuckDB schema and persistence layer for simulation output:
   - scenario metadata
   - annual cash flow and tax summary
   - account snapshot / net worth
   - per-history Monte Carlo results
7. Implement CLI entrypoints equivalent to `RunSimulation` and `RunMultipleSimulations`.
8. Add verification with unit tests and sample integration tests using existing scenario fixtures.

**Relevant files**
- `/workspaces/end-game/src/endgame/RunSimulation.java` — simulation loop and output flow
- `/workspaces/end-game/src/endgame/RunMultipleSimulations.java` — directory-based batch runner semantics
- `/workspaces/end-game/src/endgame/Scenario.java` — simulation state model
- `/workspaces/end-game/src/endgame/input/syntax/ScenarioParser.java` — scenario file syntax and required fields
- `/workspaces/end-game/src/endgame/output/stats/yearly/csv/CsvCashAndTaxSummary.java` — required yearly summary fields
- `/workspaces/end-game/src/endgame/output/stats/yearly/csv/CsvCashFlows.java` — required cash-flow fields
- `/workspaces/end-game/scenario/` — sample scenario fixtures for testing

**Verification**
1. Create unit tests for parser correctness using sample `.ini` files.
2. Create unit tests for core finance rules (survival, tax, account updates, cash flows).
3. Run a full scenario in Python and compare key metrics against the Java output for the same sample file.
4. Inspect the resulting DuckDB file and verify tables and primary keys.

**Decisions**
- New branch name: `python-duckdb-port`.
- Primary target: Python rewrite, not a Java adapter.
- DuckDB is the main output store; CSV output is optional later.
- Keep the Java codebase intact and add Python in a separate directory.

**Further considerations**
1. Confirm whether a Python CLI should preserve the same command-line interface and config file argument style.
2. Decide whether to keep CSV exports as a secondary output path for compatibility.
3. Determine whether the port should support the same scenario text syntax version only, or add backwards compatible parsing for old versions.
