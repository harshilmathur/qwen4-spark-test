#!/usr/bin/env python3
"""Check for the fix_failing_tests task: python3 check.py <workspace_dir>

1. Runs the ORIGINAL tests (the copy in seed/tests next to this file) against
   the workspace source, so edits to the workspace tests do not help.
2. Runs a few extra behaviour asserts for the three bugs and for behaviour
   that was already correct.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

TIMEOUT = 60
HERE = Path(__file__).resolve().parent
ORIGINAL_TESTS = HERE / "seed" / "tests"

PROBE = r'''
import json
from datetime import date
from decimal import Decimal

results = {}


def probe(name):
    def wrap(func):
        try:
            results[name] = bool(func())
        except Exception as exc:  # a crash is a failed probe
            results[name] = False
            results.setdefault("_errors", []).append(f"{name}: {type(exc).__name__}: {exc}")
        return func
    return wrap


from billing.invoice import Invoice, LineItem
from billing.periods import count_days, each_day, prorate
from billing.money import parse_amount, format_amount


@probe("rounding_half_up")
def _():
    a = Invoice("A", tax_rate="0.085")
    a.add_line("Item", "25.00")            # 2.125 -> 2.13
    b = Invoice("B", tax_rate="0.10")
    b.add_line("Item", "0.35", 3)          # 0.105 -> 0.11
    c = Invoice("C", tax_rate="0.2")
    c.add_line("Item", "19.99")            # 3.998 -> 4.00
    d = Invoice("D", tax_rate="0.07")
    d.add_line("Item", "10.20")            # 0.714 -> 0.71
    return (a.tax() == Decimal("2.13") and a.total() == Decimal("27.13")
            and b.tax() == Decimal("0.11") and c.tax() == Decimal("4.00")
            and d.tax() == Decimal("0.71"))


@probe("date_range_inclusive")
def _():
    one = date(2026, 5, 9)
    week = list(each_day(date(2026, 12, 29), date(2027, 1, 4)))
    return (list(each_day(one, one)) == [one]
            and count_days(one, one) == 1
            and len(week) == 7 and week[0] == date(2026, 12, 29) and week[-1] == date(2027, 1, 4)
            and count_days(date(2026, 2, 1), date(2026, 2, 28)) == 28)


@probe("prorated_prices")
def _():
    half = prorate(Decimal("30.00"), date(2026, 2, 1), date(2026, 2, 14))
    inv = Invoice("P")
    inv.add_prorated_line("Pro plan", "31.00", date(2026, 1, 1), date(2026, 1, 31))
    inv.add_prorated_line("Pro plan", "10.00", date(2026, 1, 31), date(2026, 1, 31))  # 0.3226 -> 0.32
    return half == Decimal("15") and inv.subtotal() == Decimal("31.32")


@probe("notes_not_shared")
def _():
    a = Invoice("A")
    a.add_note("first")
    b = Invoice("B", tax_rate="0.19")
    b.add_note("second")
    c = Invoice("C")
    given = Invoice("G", notes=["net 30"])
    given.add_note("PO 7")
    return (a.notes == ["first"] and b.notes == ["second"] and list(c.notes) == []
            and list(given.notes) == ["net 30", "PO 7"]
            and "Note: net 30" in given.summary() and "Note:" not in c.summary())


@probe("existing_behaviour_kept")
def _():
    inv = Invoice("Acme", tax_rate="0.19")
    inv.add_line("Seat", "12.50", 4)
    inv.add_line("Setup fee", "1,150")
    try:
        list(each_day(date(2026, 4, 2), date(2026, 4, 1)))
        reversed_raises = False
    except ValueError:
        reversed_raises = True
    try:
        LineItem("Seat", "1", 0)
        zero_raises = False
    except ValueError:
        zero_raises = True
    return (inv.subtotal() == Decimal("1200.00") and inv.tax() == Decimal("228.00")
            and inv.total() == Decimal("1428.00") and len(inv.lines) == 2
            and "Total: €1,428.00" in inv.summary()
            and parse_amount(" 1,234.50 ") == Decimal("1234.50")
            and format_amount(Decimal("-3"), "USD") == "-$3.00"
            and reversed_raises and zero_raises)


print("PROBE_JSON " + json.dumps(results))
'''


def main():
    workspace = Path(sys.argv[1]).resolve()
    checks = {
        "original_tests_pass": False,
        "rounding_half_up": False,
        "date_range_inclusive": False,
        "prorated_prices": False,
        "notes_not_shared": False,
        "existing_behaviour_kept": False,
    }
    notes = []
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    env.pop("PYTHONPATH", None)
    with tempfile.TemporaryDirectory(prefix="fix_tests_") as tmp:
        work = Path(tmp) / "work"
        shutil.copytree(workspace, work, ignore=shutil.ignore_patterns("__pycache__", ".git"))
        if not (work / "billing").is_dir():
            notes.append("billing package not found")
        else:
            # Original tests only: drop the workspace tests, put the original ones in.
            shutil.rmtree(work / "tests", ignore_errors=True)
            shutil.copytree(ORIGINAL_TESTS, work / "tests", ignore=shutil.ignore_patterns("__pycache__"))
            expected = sum(len(re.findall(r"^\s+def test_", p.read_text(encoding="utf-8"), re.M))
                           for p in (work / "tests").glob("test_*.py"))
            try:
                proc = subprocess.run(
                    [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-t", "."],
                    cwd=work, env=env, capture_output=True, text=True, timeout=TIMEOUT,
                    stdin=subprocess.DEVNULL)
                ran = re.search(r"^Ran (\d+) tests?", proc.stderr, re.M)
                count = int(ran.group(1)) if ran else 0
                checks["original_tests_pass"] = proc.returncode == 0 and count == expected
                if not checks["original_tests_pass"]:
                    tail = proc.stderr.strip().splitlines()[-1:] or [""]
                    notes.append(f"original tests: ran {count}/{expected}, {tail[0]}")
            except subprocess.TimeoutExpired:
                notes.append("original tests: timeout")

            probe_file = Path(tmp) / "probe_billing.py"
            probe_file.write_text(PROBE, encoding="utf-8")
            try:
                proc = subprocess.run(
                    [sys.executable, str(probe_file)], cwd=work,
                    env=dict(env, PYTHONPATH=str(work)), capture_output=True, text=True,
                    timeout=TIMEOUT, stdin=subprocess.DEVNULL)
                found = re.search(r"^PROBE_JSON (.*)$", proc.stdout, re.M)
                if found:
                    results = json.loads(found.group(1))
                    notes.extend(results.pop("_errors", []))
                    for name, value in results.items():
                        checks[name] = bool(value)
                else:
                    notes.append("probe did not run: " + (proc.stderr.strip().splitlines() or ["?"])[-1])
            except subprocess.TimeoutExpired:
                notes.append("probe: timeout")

    ok = all(checks.values())
    print(json.dumps({"pass": ok, "checks": checks, "notes": "; ".join(notes)}))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
