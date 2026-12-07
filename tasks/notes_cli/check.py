#!/usr/bin/env python3
"""Check for the notes_cli task: python3 check.py <workspace_dir>

Drives notes.py as a user does, in a temp copy of the workspace, and reads
behaviour from stdout. It does not look at wording or layout: it only looks
for the note text (present or absent) and for a change in the listing.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

TIMEOUT = 20

A = "buy oat milk and eggs"
B = "email Priya the quarterly numbers"
C = "fix the homework printer"
D = "book dentist appointment"


class Cli:
    def __init__(self, cwd, home):
        self.cwd = cwd
        self.env = dict(os.environ, HOME=str(home), PYTHONDONTWRITEBYTECODE="1")
        self.crashed = False

    def run(self, *args):
        try:
            proc = subprocess.run(
                [sys.executable, "notes.py", *args], cwd=self.cwd, env=self.env,
                capture_output=True, text=True, timeout=TIMEOUT, stdin=subprocess.DEVNULL)
        except subprocess.TimeoutExpired:
            self.crashed = True
            return 124, "", "timeout"
        if "Traceback (most recent call last)" in proc.stderr + proc.stdout:
            self.crashed = True
        return proc.returncode, proc.stdout, proc.stderr

    def out(self, *args):
        return self.run(*args)[1]


def has(text, note):
    return note.casefold() in text.casefold()


def line_of(text, note):
    for line in text.splitlines():
        if has(line, note):
            return line.strip()
    return None


def main():
    workspace = Path(sys.argv[1]).resolve()
    checks = {}
    notes = []
    with tempfile.TemporaryDirectory(prefix="notes_cli_") as tmp:
        work = Path(tmp) / "work"
        home = Path(tmp) / "home"
        home.mkdir()
        shutil.copytree(workspace, work, ignore=shutil.ignore_patterns("__pycache__", "*.json", ".git"))
        if not (work / "notes.py").is_file():
            print(json.dumps({"pass": False, "checks": {"notes_py_exists": False},
                              "notes": "notes.py not found in the workspace"}))
            return 1
        cli = Cli(work, home)

        # 1. An empty start is not an error.
        rc, _, _ = cli.run("list")
        empty_ok = rc == 0 and not cli.crashed

        # 2. Add four notes; all of them show in the list.
        rcs = [
            cli.run("add", A, "--tag", "home", "--tag", "shopping")[0],
            cli.run("add", B, "--tag", "work")[0],
            cli.run("add", C, "--tag", "home")[0],
            cli.run("add", D)[0],
        ]
        listing = cli.out("list")
        checks["add_and_list"] = all(rc == 0 for rc in rcs) and all(has(listing, n) for n in (A, B, C, D))

        # 3. Data is in a JSON file in the current directory.
        found = False
        for path in work.rglob("*.json"):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if "oat milk" in json.dumps(data):
                found = True
        checks["persists_to_json"] = found

        # 4. Tag filter.
        work_only = cli.out("list", "--tag", "work")
        home_only = cli.out("list", "--tag", "home")
        checks["tag_filter"] = (
            has(work_only, B) and not any(has(work_only, n) for n in (A, C, D))
            and has(home_only, A) and has(home_only, C)
            and not has(home_only, B) and not has(home_only, D))

        # 5. Search, case-insensitive.
        milk = cli.out("search", "MILK")
        printer = cli.out("search", "printer")
        checks["search"] = (
            has(milk, A) and not any(has(milk, n) for n in (B, C, D))
            and has(printer, C) and not any(has(printer, n) for n in (A, B, D)))

        # 6. done 2 changes how note B shows; the other notes stay as they were.
        before = cli.out("list")
        rc_done, _, _ = cli.run("done", "2")
        after = cli.out("list")
        still_all = all(has(after, n) for n in (A, B, C, D))
        b_before, b_after = line_of(before, B), line_of(after, B)
        if b_before != b_after:
            others_same = all(line_of(before, n) == line_of(after, n) for n in (A, C, D))
            checks["done_marks_note"] = rc_done == 0 and still_all and others_same
        else:
            # Multi-line layouts: the status can be on a different line.
            checks["done_marks_note"] = rc_done == 0 and still_all and before.strip() != after.strip()
            notes.append("done: note line did not change, accepted a change elsewhere in the listing")

        # 7. Delete, and ids do not shift after a delete.
        rc_del1, _, _ = cli.run("delete", "1")
        after_first = cli.out("list")
        first_ok = rc_del1 == 0 and not has(after_first, A) and all(has(after_first, n) for n in (B, C, D))
        rc_del3, _, _ = cli.run("delete", "3")
        after_second = cli.out("list")
        checks["delete"] = first_ok
        checks["ids_stable_after_delete"] = (
            first_ok and rc_del3 == 0 and not has(after_second, C)
            and has(after_second, B) and has(after_second, D))

        # 8. Unknown ids: no traceback, no data loss.
        crashed_before = cli.crashed
        cli.crashed = False
        cli.run("delete", "99")
        cli.run("done", "99")
        final = cli.out("list")
        checks["unknown_id_handled"] = not cli.crashed and has(final, B) and has(final, D) and not has(final, A)

        # 9. Empty start is fine, and no traceback or timeout in the normal steps.
        checks["runs_clean"] = empty_ok and not crashed_before

    ok = all(checks.values())
    print(json.dumps({"pass": ok, "checks": checks, "notes": "; ".join(notes)}))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
