# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Purpose

Monitor daily data loads for freshness, volume, schema, completeness and distribution problems, and use AI to explain the likely cause in plain English.

## Stack

- Python 3
- pytest
- pandas
- DuckDB (local storage)
- anthropic SDK (incident summaries)

## Commands

Run these from the repo root in Windows PowerShell.

```powershell
# Set up a virtual environment (first time only)
python -m venv .venv

# Activate it (each new terminal)
.\.venv\Scripts\Activate.ps1

# Install the package in editable mode, plus dev tools (first time only)
# Dependencies live in pyproject.toml. Code edits apply without reinstalling.
pip install -e ".[dev]"

# Run all tests
pytest

# Run one test file, or one test
pytest tests/test_smoke.py
pytest tests/test_smoke.py::test_package_imports

# Generate 60 days of fake order files into data/raw (6 problem days built in)
python -m data_load_monitor.generate --days 60 --seed 42 --start 2026-10-01

# Check every day, or one day. Results go to data/monitor.duckdb
python -m data_load_monitor.run --all
python -m data_load_monitor.run --date 2026-10-30
```

AI summaries are on when `ANTHROPIC_API_KEY` is set (copy `.env.example` to `.env`). The model comes from `DLM_MODEL` (default `claude-haiku-5-5`). With no key, a rule-based summary is used.

## How it works

1. `loader.py` reduces a day's file to a `DayProfile` of aggregates only (row count, types, null rates, regions, medians). Checks and the AI step only see profiles, never rows.
2. `checks/` holds one pure function per check. Each returns `CheckResult`s with status `pass`, `warn`, `fail` or `skip`. `checks/suite.py` runs them all.
3. Baselines come from `day_profiles`, using passed days only (`baseline.py`). Volume uses the last 4 same weekdays. Other checks use the trailing 14 days. Fewer than 7 passed days means `skip`.
4. `run.py` saves every result to `check_results`. Days with any `fail` go to `quarantine`, not `orders`, and get an incident in `incidents`.
5. Thresholds live in `config.py`.

## Layout

- `src/data_load_monitor/`: Code.
- `tests/`: Tests.
- `data/`: Local sample files. Ignored by git.

## Rules

- Never commit real data.
- Keep `data/` and `.env` in `.gitignore`.
- Use only fake or public sample data.
- Add type hints and keep functions small.
- Every script must be runnable from the command line.
