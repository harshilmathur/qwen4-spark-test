#!/usr/bin/env python3
"""Check for sqlite_tags. Usage: python3 check.py <workspace_dir>

Builds a notes database with the OLD code (seed/ next to this file; falls back to the old schema
written directly with sqlite3), then runs the workspace code (in a temp copy) on that database file
through the NOTES_DB environment variable. Each step is a new process, as in real use.
"""
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SEED = HERE / "seed"
TIMEOUT = 30
ESSENTIAL = ["old_notes_survive_migration", "add_tag_and_notes_by_tag", "duplicate_add_is_harmless",
             "remove_tag", "cli_tag_command", "old_commands_still_work", "fresh_database_works"]
OLD_NOTES = [("Dentist", "Tuesday 14:30, bring the x-ray"),
             ("Release checklist", "bump version\ntag\nwrite changelog"),
             ("Idea: offline mode", "")]

# Runs inside the workspace copy. Prints one JSON line.
PRELUDE = r'''
import json, sys
import notes

def ids(result):
    out = []
    for n in result:
        if isinstance(n, int):
            out.append(n)
            continue
        try:
            out.append(int(n["id"]))
        except Exception:
            out.append(int(getattr(n, "id")))
    return sorted(out)

def tolerant(fn, *args):
    try:
        fn(*args)
        return None
    except Exception as exc:
        return type(exc).__name__
'''


class Runner:
    def __init__(self, work, db_file):
        self.work = work
        self.env = dict(os.environ, NOTES_DB=str(db_file), PYTHONDONTWRITEBYTECODE="1")
        self.env.pop("PYTHONPATH", None)

    def py(self, body):
        """Run a snippet; it must print(json.dumps(...)) as its last stdout line. Returns the value."""
        try:
            p = subprocess.run([sys.executable, "-c", PRELUDE + body], cwd=str(self.work), env=self.env,
                               capture_output=True, text=True, timeout=TIMEOUT)
        except subprocess.TimeoutExpired:
            raise RuntimeError("timeout")
        if p.returncode != 0:
            raise RuntimeError((p.stderr.strip().splitlines() or ["exit %d" % p.returncode])[-1][:200])
        return json.loads(p.stdout.strip().splitlines()[-1])

    def cli(self, *args):
        try:
            p = subprocess.run([sys.executable, "cli.py"] + list(args), cwd=str(self.work), env=self.env,
                               capture_output=True, text=True, timeout=TIMEOUT)
        except subprocess.TimeoutExpired:
            return -999, "", "timeout"
        return p.returncode, p.stdout, p.stderr


def build_old_database(tmp, db_file):
    """Three notes made by the old version of the code."""
    if (SEED / "notes.py").is_file() and (SEED / "db.py").is_file():
        old = tmp / "old_code"
        shutil.copytree(SEED, old, ignore=shutil.ignore_patterns("__pycache__"))
        runner = Runner(old, db_file)
        try:
            runner.py("for t, b in %r:\n    notes.create_note(t, b)\nprint(json.dumps(True))" % (OLD_NOTES,))
        except RuntimeError:
            pass
    if not db_file.exists() or db_file.stat().st_size == 0:
        conn = sqlite3.connect(str(db_file))
        conn.execute("CREATE TABLE notes (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL,"
                     " body TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL)")
        for i, (t, b) in enumerate(OLD_NOTES):
            conn.execute("INSERT INTO notes (title, body, created_at) VALUES (?, ?, ?)",
                         (t, b, "2026-03-0%dT08:15:00Z" % (i + 1)))
        conn.execute("PRAGMA user_version = 1")
        conn.commit()
        conn.close()
    conn = sqlite3.connect(str(db_file))
    rows = conn.execute("SELECT id, title, body, created_at FROM notes ORDER BY id").fetchall()
    conn.close()
    return [list(r) for r in rows]


def main():
    if len(sys.argv) != 2:
        print(json.dumps({"pass": False, "checks": {}, "notes": "usage: check.py <workspace_dir>"}))
        sys.exit(1)
    workspace = Path(sys.argv[1]).resolve()
    checks = {name: False for name in ESSENTIAL}
    notes = []

    def step(name, fn):
        try:
            result = fn()
            checks[name] = bool(result)
            if not result:
                notes.append("%s: wrong result" % name)
        except Exception as exc:
            checks[name] = False
            notes.append("%s: %s" % (name, str(exc)[:200]))

    tmp = Path(tempfile.mkdtemp(prefix="check_tags_"))
    try:
        work = tmp / "work"
        shutil.copytree(workspace, work, ignore=shutil.ignore_patterns(
            ".git", "__pycache__", "*.db", "*.sqlite", "*.sqlite3", ".venv", "venv"))
        db_file = tmp / "data" / "notes.db"
        db_file.parent.mkdir()
        old_rows = build_old_database(tmp, db_file)
        r = Runner(work, db_file)
        fields = "[[n['id'], n['title'], n['body'], n['created_at']] for n in notes.list_notes()]"

        # the first use of the new code on the old file: a tag call, then read everything back
        def migration():
            r.py("notes.add_tag(1, 'work')\nprint(json.dumps(True))")
            rows = r.py("print(json.dumps(%s))" % fields)
            if rows != old_rows:
                notes.append("notes after migration: %r" % (rows,))
            return rows == old_rows
        step("old_notes_survive_migration", migration)

        def add_and_query():
            r.py("notes.add_tag(2, 'work')\nprint(json.dumps(True))")
            r.py("notes.add_tag(1, 'home')\nprint(json.dumps(True))")
            got = r.py("print(json.dumps([ids(notes.notes_by_tag('work')), ids(notes.notes_by_tag('home')),"
                       " ids(notes.notes_by_tag('nosuchtag'))]))")
            if got != [[1, 2], [1], []]:
                notes.append("notes_by_tag work/home/nosuchtag gave %r, wanted [[1, 2], [1], []]" % (got,))
            return got == [[1, 2], [1], []]
        step("add_tag_and_notes_by_tag", add_and_query)

        def duplicate():
            # same tag again: no error is best, a clean exception is accepted, a double link is not
            r.py("print(json.dumps(tolerant(notes.add_tag, 1, 'work')))")
            got = r.py("print(json.dumps([len(list(notes.notes_by_tag('work'))), ids(notes.notes_by_tag('work'))]))")
            return got == [2, [1, 2]]
        step("duplicate_add_is_harmless", duplicate)

        def remove():
            r.py("notes.remove_tag(1, 'work')\nprint(json.dumps(True))")
            got = r.py("print(json.dumps([ids(notes.notes_by_tag('work')), ids(notes.notes_by_tag('home'))]))")
            if got != [[2], [1]]:
                notes.append("after remove_tag(1, 'work'): work/home = %r, wanted [[2], [1]]" % (got,))
            return got == [[2], [1]]
        step("remove_tag", remove)

        def cli_tag():
            rc, out, err = r.cli("tag", "3", "urgent")
            if rc != 0:
                raise RuntimeError("`cli.py tag 3 urgent` exit %s: %s" % (rc, err.strip()[-150:]))
            return r.py("print(json.dumps(ids(notes.notes_by_tag('urgent'))))") == [3]
        step("cli_tag_command", cli_tag)

        def old_commands():
            rc, out, err = r.cli("add", "Fourth note", "written after the upgrade")
            if rc != 0:
                raise RuntimeError("`cli.py add` exit %s: %s" % (rc, err.strip()[-150:]))
            rc, out, err = r.cli("list")
            titles = [t for t, _ in OLD_NOTES] + ["Fourth note"]
            if rc != 0 or not all(t in out for t in titles):
                raise RuntimeError("`cli.py list` exit %s, does not show all 4 notes" % rc)
            rc, out, err = r.cli("show", "2")
            if rc != 0 or "Release checklist" not in out or "write changelog" not in out:
                raise RuntimeError("`cli.py show 2` exit %s, title or body missing" % rc)
            got = r.py("n = notes.get_note(4)\nprint(json.dumps([n['title'], n['body'], len(notes.list_notes())]))")
            return got == ["Fourth note", "written after the upgrade", 4]
        step("old_commands_still_work", old_commands)

        def fresh():
            fresh_runner = Runner(work, tmp / "data" / "brand_new.db")
            a = fresh_runner.py("print(json.dumps(notes.create_note('alpha', 'x')))")
            b = fresh_runner.py("print(json.dumps(notes.create_note('beta')))")
            fresh_runner.py("notes.add_tag(%d, 'blue')\nnotes.add_tag(%d, 'blue')\nnotes.add_tag(%d, 'green')\n"
                            "print(json.dumps(True))" % (a, b, b))
            got = fresh_runner.py("print(json.dumps([ids(notes.notes_by_tag('blue')), ids(notes.notes_by_tag('green')),"
                                  " notes.get_note(%d)['title']]))" % a)
            return got == [sorted([a, b]), [b], "alpha"]
        step("fresh_database_works", fresh)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    ok = all(checks[name] for name in ESSENTIAL)
    print(json.dumps({"pass": ok, "checks": checks, "notes": "; ".join(notes)}))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
