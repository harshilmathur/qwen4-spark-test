#!/usr/bin/env python3
"""Rebuild seed/sales.csv (fixed seed). Run: python3 make_data.py

Not part of the task workspace. The generator lives in check.py so that the
check can make a second export of the same shape.
"""
from datetime import date
from pathlib import Path

from check import generate_csv, truth_from_csv

SEED = 20261206

if __name__ == "__main__":
    text = generate_csv(SEED, date(2026, 1, 1), days=181, rows=400)
    out = Path(__file__).resolve().parent / "seed" / "sales.csv"
    out.write_text(text, encoding="utf-8")
    truth = truth_from_csv(text)
    print("rows:", len(text.splitlines()) - 1, "total:", truth["total"])
    for month, amount in sorted(truth["months"].items()):
        print(" ", month, amount)
    for name, amount in truth["ranked"]:
        print(" ", name, amount)
