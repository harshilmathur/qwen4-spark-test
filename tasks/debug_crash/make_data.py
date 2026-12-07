#!/usr/bin/env python3
"""Rebuild seed/app.log (fixed seed). Run: python3 make_data.py

Not part of the task workspace. The generator lives in check.py so that the
check can make a second log of the same shape.
"""
from datetime import datetime, timezone
from pathlib import Path

from check import generate_log, truth_from_log

SEED = 1103

if __name__ == "__main__":
    text = generate_log(SEED, datetime(2026, 11, 3, 0, 0, 0, tzinfo=timezone.utc), entries=320, host_lines=3)
    out = Path(__file__).resolve().parent / "seed" / "app.log"
    out.write_text(text, encoding="utf-8")
    print(len(text.splitlines()), "lines", truth_from_log(text))
