#!/usr/bin/env python3
"""Check for write_tests. Usage: python3 check.py <workspace_dir>

Runs the agent's test_pricing.py (python3 -m unittest test_pricing) against the correct module
(seed/pricing.py next to this file; must pass) and against 5 mutants made here by text substitution.
The tests must fail on at least 4 of the 5 mutants.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ORIGINAL = HERE / "seed" / "pricing.py"
TIMEOUT = 120
MIN_TESTS = 8
MIN_KILLED = 4
ESSENTIAL = ["test_file_exists", "tests_pass_on_correct_module", "enough_tests",
             "module_not_changed", "mutants_killed_4_of_5"]

# name -> (text in the original, replacement)
MUTANTS = {
    "mutant_boundary": ("if quantity >= minimum:", "if quantity > minimum:"),
    "mutant_wrong_operator": ("merchandise = round(subtotal - discount, 2)",
                              "merchandise = round(subtotal + discount, 2)"),
    "mutant_dropped_rounding": ("return round(amount * TAX_RATES[key], 2)",
                                "return amount * TAX_RATES[key]"),
    "mutant_swapped_tier": ("VOLUME_TIERS = [(100, 0.15), (50, 0.10), (10, 0.05)]",
                            "VOLUME_TIERS = [(100, 0.15), (50, 0.05), (10, 0.10)]"),
    "mutant_ignored_expiry": ("if today > coupon.expires:", "if False:"),
}
SKIP = shutil.ignore_patterns(".git", "__pycache__", ".venv", "venv", "node_modules")


def run_tests(workspace, module_source, tmp, label):
    """Copy the workspace, put `module_source` in as pricing.py, run the tests.
    Returns (passed, tests_run, tail_of_output)."""
    work = tmp / label
    shutil.copytree(workspace, work, ignore=SKIP)
    (work / "pricing.py").write_text(module_source)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    env.pop("PYTHONPATH", None)
    try:
        p = subprocess.run([sys.executable, "-m", "unittest", "test_pricing"], cwd=str(work),
                           capture_output=True, text=True, timeout=TIMEOUT, env=env)
    except subprocess.TimeoutExpired:
        return False, 0, "timeout"
    out = p.stdout + p.stderr
    m = re.search(r"^Ran (\d+) tests? in", out, re.M)
    ran = int(m.group(1)) if m else 0
    return p.returncode == 0 and ran > 0, ran, out.strip()[-300:]


def main():
    if len(sys.argv) != 2:
        print(json.dumps({"pass": False, "checks": {}, "notes": "usage: check.py <workspace_dir>"}))
        sys.exit(1)
    workspace = Path(sys.argv[1]).resolve()
    checks = {name: False for name in ESSENTIAL}
    checks.update({name: False for name in MUTANTS})
    notes = ["essential: %s; the mutant_* entries are informative only" % ", ".join(ESSENTIAL)]
    original = ORIGINAL.read_text()

    tmp = Path(tempfile.mkdtemp(prefix="check_tests_"))
    try:
        test_file = workspace / "test_pricing.py"
        checks["test_file_exists"] = test_file.is_file()
        if not checks["test_file_exists"]:
            notes.append("test_pricing.py not found in the workspace root")
        else:
            ws_module = workspace / "pricing.py"
            checks["module_not_changed"] = ws_module.is_file() and \
                ws_module.read_text().strip() == original.strip()
            if not checks["module_not_changed"]:
                notes.append("pricing.py was changed (the request said not to)")

            passed, ran, tail = run_tests(workspace, original, tmp, "original")
            checks["tests_pass_on_correct_module"] = passed
            checks["enough_tests"] = ran >= MIN_TESTS
            notes.append("%d tests" % ran)
            if not passed:
                notes.append("tests fail on the correct module: " + tail.replace("\n", " | ")[-200:])
            else:
                killed = 0
                for name, (old, new) in MUTANTS.items():
                    if original.count(old) != 1:
                        notes.append("%s: substitution does not apply, check is broken" % name)
                        continue
                    ok, _, _ = run_tests(workspace, original.replace(old, new), tmp, name)
                    checks[name] = not ok          # the tests must FAIL on a mutant
                    killed += int(not ok)
                checks["mutants_killed_4_of_5"] = killed >= MIN_KILLED
                notes.append("mutants killed: %d of %d" % (killed, len(MUTANTS)))
                survivors = [n for n in MUTANTS if not checks[n]]
                if survivors:
                    notes.append("survived: " + ", ".join(survivors))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    ok = all(checks[name] for name in ESSENTIAL)
    print(json.dumps({"pass": ok, "checks": checks, "notes": "; ".join(notes)}))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
