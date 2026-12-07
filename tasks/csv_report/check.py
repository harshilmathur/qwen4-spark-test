#!/usr/bin/env python3
"""Check for the csv_report task: python3 check.py <workspace_dir>

Runs `python3 report.py` in a temp copy of the workspace (with the original
sales.csv from seed/ put back) and looks for the right numbers in report.md.
The truth is computed here from the CSV. Number format is free: 12,345.67 or
12345.67 or 12346 are all accepted. A second run on a fresh CSV that this
check generates proves that the numbers are computed, not typed in.
"""
import csv
import io
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

TIMEOUT = 60
HERE = Path(__file__).resolve().parent
SEED_CSV = HERE / "seed" / "sales.csv"

# (name, unit price, relative demand)
PRODUCTS = [
    ("Standing Desk", "389.00", 6),
    ("Mechanical Keyboard", "119.00", 16),
    ("Noise Cancelling Headphones", "249.00", 6),
    ("Monitor Arm", "84.50", 13),
    ("Webcam HD", "59.00", 13),
    ("USB-C Hub", "42.90", 12),
    ("Laptop Stand", "34.99", 10),
    ("Wireless Mouse", "27.50", 9),
    ("Desk Lamp", "39.99", 5),
    ("Desk Mat", "18.00", 5),
    ("Cable Organizer", "9.99", 3),
    ("Footrest", "31.00", 2),
]


def messy(name, rng):
    style = rng.choice(["upper", "lower", "pad", "swap", "pad_lower"])
    if style == "upper":
        return name.upper()
    if style == "lower":
        return name.lower()
    if style == "pad":
        return "  " + name + " "
    if style == "swap":
        return " " + name.swapcase()
    return name.lower() + "   "


def generate_csv(seed, first_day, days=181, rows=400):
    """Sales export text: `rows` data rows, plus blank rows. Deterministic for a seed."""
    rng = random.Random(seed)
    names = [p[0] for p in PRODUCTS]
    weights = [p[2] for p in PRODUCTS]
    prices = {p[0]: Decimal(p[1]) for p in PRODUCTS}
    records = []
    for _ in range(rows):
        day = first_day + timedelta(days=rng.randrange(days))
        name = rng.choices(names, weights)[0]
        qty = rng.choices([1, 2, 3, 4, 5], [50, 25, 12, 8, 5])[0]
        records.append([day, name, qty, prices[name] * qty])
    # Refunds: a later row with a negative quantity and amount for an earlier sale.
    for index in rng.sample(range(rows), 7):
        day, name, qty, amount = records[index]
        records[index] = [min(day + timedelta(days=rng.randint(2, 9)), first_day + timedelta(days=days - 1)),
                          name, -1, -prices[name]]
    records.sort(key=lambda r: r[0])
    lines = ["date,order_id,product,quantity,amount"]
    blank_after = set(rng.sample(range(20, rows - 20), 5))
    empty_fields_after = rng.choice([i for i in range(20, rows - 20) if i not in blank_after])
    for index, (day, name, qty, amount) in enumerate(records):
        shown = messy(name, rng) if rng.random() < 0.12 else name
        lines.append(f"{day.isoformat()},{10001 + index},{shown},{qty},{amount:.2f}")
        if index in blank_after:
            lines.append("")
        if index == empty_fields_after:
            lines.append(",,,,")
    return "\n".join(lines) + "\n"


def truth_from_csv(text):
    """Total, revenue per month (YYYY-MM) and revenue per product (lower-case, trimmed)."""
    total = Decimal("0")
    months = defaultdict(Decimal)
    products = defaultdict(Decimal)
    for row in csv.DictReader(io.StringIO(text)):
        if not row.get("date") or not (row.get("amount") or "").strip():
            continue
        amount = Decimal(row["amount"].strip())
        total += amount
        months[row["date"].strip()[:7]] += amount
        products[" ".join(row["product"].split()).casefold()] += amount
    ranked = sorted(products.items(), key=lambda item: -item[1])
    return {"total": total, "months": dict(months), "top5": ranked[:5], "ranked": ranked}


NUMBER = re.compile(r"(?<![\d.])-?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?")


def numbers_in(text):
    """All numbers in a piece of text as (value, is_integer_form)."""
    found = []
    for token in NUMBER.findall(text):
        plain = token.replace(",", "")
        try:
            found.append((Decimal(plain), "." not in plain))
        except ArithmeticError:
            continue
    return found


def has_amount(text, amount):
    """True if `amount` is in the text: to the cent, or rounded to a whole number."""
    for value, is_int in numbers_in(text):
        value = abs(value) if amount >= 0 else value
        if abs(value - amount) < Decimal("0.006"):
            return True
        if is_int and abs(value - amount) <= Decimal("0.5"):
            return True
        if not is_int and abs(value - amount) <= Decimal("0.05") and value == value.quantize(Decimal("0.1")):
            return True  # one decimal, for example 1234.5
    return False


def norm(text):
    return " ".join(text.replace("|", " ").replace("*", " ").replace("`", " ").split()).casefold()


def verify(report, truth):
    """Returns dict of sub-results for one report text."""
    lines = report.splitlines()
    normed = [norm(line) for line in lines]
    result = {"total": has_amount(report, truth["total"])}
    result["months"] = all(has_amount(report, amount) for amount in truth["months"].values())
    positions = []
    for name, amount in truth["top5"]:
        where = None
        for index, line in enumerate(normed):
            if name in line and has_amount(" ".join(lines[index:index + 3]), amount):
                where = index
                break
        positions.append(where)
    result["top5"] = all(p is not None for p in positions)
    result["top5_order"] = result["top5"] and positions == sorted(positions)
    return result


def run_report(workspace, csv_text, tmp, label):
    """Copy the workspace, put csv_text in sales.csv, run report.py. Returns (ran_ok, report or None, note)."""
    work = Path(tmp) / label
    shutil.copytree(workspace, work, ignore=shutil.ignore_patterns("__pycache__", ".git", "report.md"))
    (work / "sales.csv").write_text(csv_text, encoding="utf-8")
    if not (work / "report.py").is_file():
        return False, None, "report.py not found"
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    try:
        proc = subprocess.run([sys.executable, "report.py"], cwd=work, env=env, capture_output=True,
                              text=True, timeout=TIMEOUT, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return False, None, f"{label}: timeout"
    note = ""
    if proc.returncode != 0:
        note = f"{label}: exit {proc.returncode}: " + (proc.stderr.strip().splitlines() or ["?"])[-1][:200]
    report_path = work / "report.md"
    report = report_path.read_text(encoding="utf-8", errors="replace") if report_path.is_file() else None
    return proc.returncode == 0, report, note


def main():
    workspace = Path(sys.argv[1]).resolve()
    checks = {"script_runs": False, "report_written": False, "total_revenue": False,
              "revenue_per_month": False, "top5_products": False, "top5_in_order": False,
              "fresh_export_correct": False}
    notes = []
    seed_text = SEED_CSV.read_text(encoding="utf-8")
    fresh_text = generate_csv(977, date(2025, 7, 1), days=184, rows=360)
    with tempfile.TemporaryDirectory(prefix="csv_report_") as tmp:
        ran, report, note = run_report(workspace, seed_text, tmp, "supplied")
        if note:
            notes.append(note)
        checks["script_runs"] = ran
        checks["report_written"] = bool(report and report.strip())
        if checks["report_written"]:
            got = verify(report, truth_from_csv(seed_text))
            checks["total_revenue"] = got["total"]
            checks["revenue_per_month"] = got["months"]
            checks["top5_products"] = got["top5"]
            checks["top5_in_order"] = got["top5_order"]
        if ran:
            ran2, report2, note2 = run_report(workspace, fresh_text, tmp, "fresh")
            if note2:
                notes.append(note2)
            if ran2 and report2:
                got2 = verify(report2, truth_from_csv(fresh_text))
                checks["fresh_export_correct"] = all(got2.values())
                if not checks["fresh_export_correct"]:
                    notes.append("fresh export: " + ", ".join(k for k, v in got2.items() if not v) + " wrong")

    ok = all(checks.values())
    print(json.dumps({"pass": ok, "checks": checks, "notes": "; ".join(notes)}))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
