# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Purpose

Monitor daily data loads for freshness, volume, schema, completeness and distribution problems, and use AI to explain the likely cause in plain English.

## Stack

- Python 3
- pytest
- pandas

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
```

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
