import argparse
import sys
from pathlib import Path

from .simulation import Simulation


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Run the end-game retirement simulator and store results in DuckDB."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    run_parser = subparsers.add_parser("run", help="Run a single scenario file.")
    run_parser.add_argument("scenario", type=Path, help="Path to a scenario .ini file.")
    run_parser.add_argument(
        "--output", type=Path, default=None, help="Optional DuckDB output file path."
    )

    multiple_parser = subparsers.add_parser(
        "run-multiple", help="Run all scenario .ini files in a directory tree."
    )
    multiple_parser.add_argument("root", type=Path, help="Root directory to search for .ini files.")
    multiple_parser.add_argument(
        "--output-dir", type=Path, default=None, help="Optional output directory for DuckDB files."
    )

    args = parser.parse_args(argv)

    if args.command == "run":
        run_one(args.scenario, args.output)
    elif args.command == "run-multiple":
        run_multiple(args.root, args.output_dir)
    else:
        parser.print_help()
        return 1
    return 0


def run_one(scenario_path: Path, output_path: Path | None):
    simulation = Simulation(scenario_path, output_path)
    simulation.run()


def run_multiple(root: Path, output_dir: Path | None):
    if not root.exists() or not root.is_dir():
        raise FileNotFoundError(f"Root directory does not exist: {root}")

    for scenario_file in sorted(root.rglob("*.ini")):
        local_output = None
        if output_dir is not None:
            output_dir.mkdir(parents=True, exist_ok=True)
            local_output = output_dir / f"{scenario_file.stem}.duckdb"
        run_one(scenario_file, local_output)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
