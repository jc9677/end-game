# Python Port of End Game

This directory contains a Python rewrite of the end-game simulator with DuckDB persistence.

## Installation

```bash
cd python
python -m pip install -r ../requirements.txt
```

## Usage

```bash
cd python
python -m endgame.cli run ../scenario/01.1/01.1-no-savings-CPP-0.ini
```

For multiple scenarios:

```bash
python -m endgame.cli run-multiple ../scenario --output-dir ../duckdb-output
```

## Testing

From the repository root:

```bash
PYTHONPATH=python python -m unittest discover -s python/tests -p 'test_*.py'
```

Or from the `python/` directory:

```bash
python -m unittest discover -s tests -p 'test_*.py'
```
