#!/usr/bin/env python3
"""Check for refactor_split. Usage: python3 check.py <workspace_dir>

The original single-file script (seed/inventory.py next to this file) is the oracle: the refactored
`python3 inventory.py <file>` must print byte-identical stdout on the seed data.json, on a generated
export and on an empty export. Also: the code is really split (3+ modules, no big monolith left), and
`--json` prints valid JSON that carries the same totals and all the items.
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
ORACLE = HERE / "seed" / "inventory.py"
SEED_DATA = HERE / "seed" / "data.json"
TIMEOUT = 30
ESSENTIAL = ["output_identical_seed_data", "output_identical_generated", "output_identical_empty",
             "split_into_modules", "json_flag_valid", "json_has_totals", "json_has_items",
             "missing_file_still_fails"]
SKIP_DIRS = {".git", "__pycache__", ".venv", "venv", "node_modules", ".pytest_cache"}


def run(cmd, cwd):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    env.pop("PYTHONPATH", None)
    try:
        p = subprocess.run(cmd, cwd=str(cwd), capture_output=True, timeout=TIMEOUT, env=env)
        return p.returncode, p.stdout, p.stderr.decode("utf-8", "replace")
    except subprocess.TimeoutExpired:
        return -999, b"", "timeout"


def generated_export():
    """A deterministic second export (own LCG, no `random`) with the messy rows the script handles."""
    state = [20260331]

    def rnd(n):
        state[0] = (state[0] * 1103515245 + 12345) % (2 ** 31)
        return (state[0] >> 8) % n

    cats = ["Bearings", "belts", "Lubricants", "FILTERS", "Seals", "Hydraulic Fittings and Hoses", ""]
    sups = ["Kessler GmbH", "omni parts", "Brightwater Industrial Distribution Ltd", "Zeta", ""]
    words = ["Roller", "Flange", "Gasket", "V-Belt", "Filter", "Grease", "Coupling", "Valve", "Sleeve", "Kit"]
    items = []
    for i in range(46):
        sku = "%s-%03d" % ("abXYmn"[rnd(3) * 2:rnd(3) * 2 + 2] or "QQ", 100 + i)
        name = " ".join(words[rnd(10)] for _ in range(1 + rnd(5))) + " %d" % rnd(900)
        qty = rnd(400) if rnd(6) else 0
        cost = (5 + rnd(90000)) / 100.0
        row = {"sku": sku, "name": name, "category": cats[rnd(len(cats))], "qty": qty,
               "unit_cost": cost, "reorder_level": rnd(120) if rnd(5) else 0,
               "pack_size": [1, 4, 6, 10, 25][rnd(5)], "supplier": sups[rnd(len(sups))],
               "last_restock": "%04d-%02d-%02d" % (2024 + rnd(2), 1 + rnd(12), 1 + rnd(28))}
        k = rnd(14)
        if k == 0:
            row["unit_cost"] = "$%.2f" % cost
        elif k == 1:
            row["unit_cost"] = "{:,.2f}".format(cost * 40)
        elif k == 2:
            row["qty"] = str(qty)
        elif k == 3:
            del row["pack_size"]
            del row["last_restock"]
        elif k == 4:
            row["qty"] = -5
        elif k == 5:
            row["unit_cost"] = "tbd"
        elif k == 6:
            row["sku"] = "  "
        items.append(row)
    # duplicates of earlier rows (second bin), a non-object row, a fractional quantity
    for idx in (2, 9, 9, 17):
        dup = dict(items[idx])
        dup["sku"] = str(dup["sku"]).lower()
        dup["qty"] = 7
        dup["last_restock"] = "2025-12-30"
        items.append(dup)
    items.insert(5, "see paper list")
    items.append({"sku": "ZZ-999", "name": "Half a pallet", "qty": 1.5, "unit_cost": 3})
    items.append({"sku": "ZZ-998", "qty": 3, "unit_cost": 0.1 + 0.2})
    return {"warehouse": "Plant 2 Spares", "as_of": "2026-01-15", "currency": "CHF", "items": items}


def scalars(node):
    if isinstance(node, dict):
        for k, v in node.items():
            yield k
            yield from scalars(v)
    elif isinstance(node, list):
        for v in node:
            yield from scalars(v)
    else:
        yield node


def numbers(node):
    out = []
    for v in scalars(node):
        if isinstance(v, bool):
            continue
        if isinstance(v, (int, float)):
            out.append(float(v))
        elif isinstance(v, str):
            m = re.fullmatch(r"\s*[^\d\-]{0,4}\s*(-?[\d,]+(?:\.\d+)?)\s*[A-Za-z]{0,4}\s*", v)
            if m:
                try:
                    out.append(float(m.group(1).replace(",", "")))
                except ValueError:
                    pass
    return out


def main():
    if len(sys.argv) != 2:
        print(json.dumps({"pass": False, "checks": {}, "notes": "usage: check.py <workspace_dir>"}))
        sys.exit(1)
    workspace = Path(sys.argv[1]).resolve()
    checks = {name: False for name in ESSENTIAL}
    notes = []
    tmp = Path(tempfile.mkdtemp(prefix="check_refactor_"))
    try:
        work = tmp / "work"
        shutil.copytree(workspace, work, ignore=shutil.ignore_patterns(*SKIP_DIRS))
        oracle_dir = tmp / "oracle"
        oracle_dir.mkdir()
        shutil.copy(ORACLE, oracle_dir / "inventory.py")

        data = tmp / "data"
        data.mkdir()
        shutil.copy(SEED_DATA, data / "data.json")
        (data / "generated.json").write_text(json.dumps(generated_export(), indent=1))
        (data / "empty.json").write_text(json.dumps({"as_of": "2026-02-01", "items": []}))
        # the documented command uses a file in the working directory
        shutil.copy(SEED_DATA, work / "data.json")

        py = sys.executable
        golden = {}
        for name in ("data.json", "generated.json", "empty.json"):
            rc, out, err = run([py, "inventory.py", str(data / name)], oracle_dir)
            if rc != 0:
                notes.append("oracle failed on %s: %s" % (name, err[-200:]))
            golden[name] = out

        if not (work / "inventory.py").is_file():
            notes.append("inventory.py is gone: the command `python3 inventory.py data.json` must still work")
        else:
            # 1-3 identical stdout
            rc, out, err = run([py, "inventory.py", "data.json"], work)
            checks["output_identical_seed_data"] = rc == 0 and out == golden["data.json"] and len(out) > 500
            if not checks["output_identical_seed_data"]:
                notes.append("data.json: exit %s, stdout differs from the original%s"
                             % (rc, (" (" + err.strip().splitlines()[-1][:120] + ")") if err.strip() else ""))
            for key, name in (("output_identical_generated", "generated.json"),
                              ("output_identical_empty", "empty.json")):
                rc, out, err = run([py, "inventory.py", str(data / name)], work)
                checks[key] = rc == 0 and out == golden[name] and len(out) > 100
                if not checks[key]:
                    notes.append("%s: exit %s, stdout differs from the original" % (name, rc))

            # 5-7 --json
            rc, out, err = run([py, "inventory.py", "data.json", "--json"], work)
            if rc != 0:
                rc, out, err = run([py, "inventory.py", "--json", "data.json"], work)
            parsed = None
            if rc == 0:
                try:
                    parsed = json.loads(out.decode("utf-8"))
                except ValueError:
                    notes.append("--json output is not valid JSON")
            else:
                notes.append("--json: exit %s %s" % (rc, err.strip()[-120:]))
            checks["json_flag_valid"] = isinstance(parsed, (dict, list)) and len(parsed) > 0
            if checks["json_flag_valid"]:
                text = golden["data.json"].decode("utf-8")
                units = float(re.search(r"^Units:\s+(\d+)", text, re.M).group(1))
                value = float(re.search(r"^Stock value:\s+([\d,.]+)", text, re.M).group(1).replace(",", ""))
                nums = numbers(parsed)
                has_units = any(abs(n - units) < 1e-9 for n in nums)
                has_value = any(abs(n - value) < 0.006 for n in nums)
                checks["json_has_totals"] = has_units and has_value
                if not checks["json_has_totals"]:
                    notes.append("--json: total units %d found=%s, stock value %.2f found=%s"
                                 % (units, has_units, value, has_value))
                skus = re.findall(r"^([A-Z]{2}-\d{4}) ", text.split("CATEGORIES")[0], re.M)
                strings = {str(v).upper() for v in scalars(parsed) if isinstance(v, str)}
                missing = [s for s in skus if s not in strings]
                checks["json_has_items"] = len(skus) == 20 and not missing
                if missing:
                    notes.append("--json: item skus missing: %s" % ", ".join(missing[:5]))

            # 8 error path kept
            rc, out, err = run([py, "inventory.py", "no_such_file.json"], work)
            checks["missing_file_still_fails"] = rc not in (0, -999) and out.strip() == b""
            if not checks["missing_file_still_fails"]:
                notes.append("missing input file: exit %s (the original exits 1 with a message on stderr)" % rc)

        # 4 really split
        sizes = {}
        for path in work.rglob("*.py"):
            rel = path.relative_to(work)
            if any(part in SKIP_DIRS for part in rel.parts) or rel.name.startswith("test_") \
                    or rel.name.endswith("_test.py") or "tests" in rel.parts:
                continue
            lines = [ln for ln in path.read_text(errors="replace").splitlines()
                     if ln.strip() and not ln.strip().startswith("#")]
            sizes[str(rel)] = len(lines)
        real = [n for n, c in sizes.items() if c >= 3]
        biggest = max(sizes.values()) if sizes else 0
        checks["split_into_modules"] = len(real) >= 3 and biggest <= 250
        if not checks["split_into_modules"]:
            notes.append("modules with code: %d (need 3+), biggest file %d code lines (limit 250; original 304)"
                         % (len(real), biggest))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    ok = all(checks[name] for name in ESSENTIAL)
    print(json.dumps({"pass": ok, "checks": checks, "notes": "; ".join(notes)}))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
