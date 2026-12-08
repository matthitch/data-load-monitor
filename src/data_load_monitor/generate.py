"""Generate fake daily order files, with a few known problem days built in.

Run: python -m data_load_monitor.generate --days 60 --seed 42 --start 2026-10-01
"""

from __future__ import annotations

import argparse
import json
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from data_load_monitor import config

REGIONS = ["North", "South", "East", "West"]
REGION_WEIGHTS = [0.30, 0.25, 0.25, 0.20]

# Product name -> (min unit price, max unit price) in dollars.
PRODUCTS: dict[str, tuple[float, float]] = {
    "Widget": (5, 15),
    "Gadget": (20, 40),
    "Gizmo": (10, 25),
    "Doohickey": (2, 8),
    "Sprocket": (15, 30),
    "Thingamajig": (40, 80),
    "Whatsit": (8, 18),
    "Contraption": (60, 120),
    "Gubbins": (3, 10),
    "Apparatus": (90, 150),
}

WEEKDAY_ORDERS = 1000
WEEKEND_ORDERS = 600
BASE_NULL_RATE = 0.005

# Day offset (from start) -> problem type. All after day 21 so baselines can build.
PROBLEM_OFFSETS: dict[int, str] = {
    24: "missing_day",
    29: "partial_load",
    34: "schema_change",
    40: "null_spike",
    46: "duplicates",
    52: "cents",
}


def file_path(out_dir: Path, day: date) -> Path:
    """Return the CSV path for one day's orders."""
    return out_dir / f"orders_{day.isoformat()}.csv"


def order_count(day: date, rng: np.random.Generator) -> int:
    """Pick a row count with a weekday/weekend pattern and some noise."""
    base = WEEKEND_ORDERS if day.weekday() >= 5 else WEEKDAY_ORDERS
    return max(1, int(rng.normal(base, base * 0.05)))


def generate_day(day: date, rng: np.random.Generator) -> pd.DataFrame:
    """Build one normal day of fake orders."""
    n = order_count(day, rng)
    products = rng.choice(list(PRODUCTS), size=n)
    low = np.array([PRODUCTS[p][0] for p in products])
    high = np.array([PRODUCTS[p][1] for p in products])
    quantity = rng.integers(1, 6, size=n)
    amount = np.round(quantity * rng.uniform(low, high), 2)
    customer_ids = pd.Series([f"C{i:06d}" for i in rng.integers(1, 20001, size=n)])
    customer_ids[rng.random(n) < BASE_NULL_RATE] = None
    return pd.DataFrame(
        {
            "order_id": [f"O{day:%Y%m%d}-{i:05d}" for i in range(n)],
            "order_date": day.isoformat(),
            "customer_id": customer_ids,
            "region": rng.choice(REGIONS, size=n, p=REGION_WEIGHTS),
            "product": products,
            "quantity": quantity,
            "amount": amount,
        }
    )


def apply_problem(
    df: pd.DataFrame, problem: str, rng: np.random.Generator
) -> pd.DataFrame | None:
    """Break a normal day in a known way. Returns None for a missing day."""
    if problem == "missing_day":
        return None
    if problem == "partial_load":
        return df[df["region"] != "West"].reset_index(drop=True)
    if problem == "schema_change":
        return df.rename(columns={"customer_id": "cust_id"})
    if problem == "null_spike":
        df = df.copy()
        df.loc[rng.random(len(df)) < 0.25, "customer_id"] = None
        return df
    if problem == "duplicates":
        extra = df.sample(frac=0.15, random_state=int(rng.integers(1_000_000)))
        return pd.concat([df, extra], ignore_index=True)
    if problem == "cents":
        df = df.copy()
        df["amount"] = (df["amount"] * 100).round(0)
        return df
    raise ValueError(f"Unknown problem type: {problem}")


def generate(out_dir: Path, start: date, days: int, seed: int) -> dict[str, str]:
    """Write one CSV per day and a JSON list of problem days. Returns that list."""
    out_dir.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)
    problems: dict[str, str] = {}
    for offset in range(days):
        day = start + timedelta(days=offset)
        df = generate_day(day, rng)
        problem = PROBLEM_OFFSETS.get(offset)
        if problem:
            problems[day.isoformat()] = problem
            df = apply_problem(df, problem, rng)
        if df is not None:
            df.to_csv(file_path(out_dir, day), index=False)
    (out_dir / config.PROBLEM_DAYS_FILE).write_text(json.dumps(problems, indent=2))
    return problems


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate fake daily order files.")
    parser.add_argument("--days", type=int, default=60)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--start", type=date.fromisoformat, default=date(2026, 10, 1))
    parser.add_argument("--out", type=Path, default=config.RAW_DIR)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    problems = generate(args.out, args.start, args.days, args.seed)
    print(f"Wrote {args.days} days to {args.out} ({len(problems)} problem days).")
    for day, problem in problems.items():
        print(f"  {day}: {problem}")


if __name__ == "__main__":
    main()
