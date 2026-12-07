#!/usr/bin/env python3
"""Check for bash_to_python. Usage: python3 check.py <workspace_dir>

Runs backup.py from a temp copy of the workspace on temp folders and looks at the results: archive
name, member names inside the tarball, ignored files, retention, log line, --dry-run, exit code.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path

TIMEOUT = 60
ESSENTIAL = ["archive_created_dated_name", "archive_contents", "ignored_files_absent",
             "default_ignore_file", "retention_keeps_newest", "log_line_appended",
             "dry_run_changes_nothing", "missing_source_fails"]

KEPT = {
    "README.md": "# webshop\n",
    "src/main.py": "print('hello')\n",
    "src/util/helpers.py": "def helper():\n    return 42\n",
    "docs/logbook.txt": "2026-01-02 deployed\n",
    "docs/my notes.txt": "a file name with a space\n",
    "docs/node_modules_notes.md": "why we vendor things\n",
}
IGNORED = {
    "app.log": "boot\n",
    "src/debug.log": "trace\n",
    "node_modules/left-pad/index.js": "module.exports = 1\n",
    "src/vendor/node_modules/dep.js": "x\n",
    ".env": "SECRET=1\n",
}
IGNORE_TEXT = "# what the backup leaves out\n\n*.log\nnode_modules\n.env\n"


def make_tree(root, files):
    for rel, text in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)


def archives_in(folder, name="webshop"):
    if not folder.is_dir():
        return []
    return sorted(p.name for p in folder.iterdir()
                  if re.fullmatch(re.escape(name) + r"-\d{8}-\d{6}\.tar\.gz", p.name))


def any_targz(folder):
    return sorted(str(p.relative_to(folder)) for p in folder.rglob("*.tar.gz")) if folder.exists() else []


def members(archive):
    """Regular-file member names, with a leading ./ removed."""
    with tarfile.open(archive, "r:gz") as tar:
        return {re.sub(r"^\./", "", m.name): m for m in tar.getmembers() if m.isfile()}


def fake_old_archives(dest, name="webshop", count=5):
    dest.mkdir(parents=True, exist_ok=True)
    names = []
    for day in range(1, count + 1):
        path = dest / ("%s-202401%02d-030000.tar.gz" % (name, day))
        path.write_bytes(b"old archive %d" % day)
        stamp = time.mktime((2024, 1, day, 3, 0, 0, 0, 0, -1))
        os.utime(path, (stamp, stamp))
        names.append(path.name)
    return names


def main():
    if len(sys.argv) != 2:
        print(json.dumps({"pass": False, "checks": {}, "notes": "usage: check.py <workspace_dir>"}))
        sys.exit(1)
    workspace = Path(sys.argv[1]).resolve()
    checks = {name: False for name in ESSENTIAL}
    notes = []
    tmp = Path(tempfile.mkdtemp(prefix="check_backup_")).resolve()
    try:
        work = tmp / "work"
        shutil.copytree(workspace, work, ignore=shutil.ignore_patterns(".git", "__pycache__", ".venv", "venv"))
        if not (work / "backup.py").is_file():
            notes.append("backup.py not found in the workspace root")
            raise SystemExit

        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        env.pop("PYTHONPATH", None)

        def backup(*args):
            try:
                p = subprocess.run([sys.executable, str(work / "backup.py")] + [str(a) for a in args],
                                   cwd=str(work), env=env, capture_output=True, text=True, timeout=TIMEOUT)
                return p.returncode, p.stdout, p.stderr
            except subprocess.TimeoutExpired:
                return -999, "", "timeout"

        src = tmp / "data" / "webshop"
        make_tree(src, KEPT)
        make_tree(src, IGNORED)
        ignore_file = tmp / "data" / "ignore-list.txt"
        ignore_file.write_text(IGNORE_TEXT)

        # --- run A: plain backup with -i into a folder that does not exist yet -------------
        dest_a = tmp / "out" / "a" / "nightly"
        rc, out, err = backup("-i", ignore_file, src, dest_a)
        made = archives_in(dest_a)
        checks["archive_created_dated_name"] = rc == 0 and len(made) == 1
        if not checks["archive_created_dated_name"]:
            notes.append("run with -i: exit %s, archives in new dest folder: %s %s"
                         % (rc, any_targz(dest_a) or "none", err.strip()[-150:]))
        else:
            try:
                names = members(dest_a / made[0])
            except (tarfile.TarError, OSError, EOFError) as exc:
                names = None
                notes.append("archive is not a readable tar.gz: %s" % exc)
            if names is not None:
                missing = [rel for rel in KEPT if "webshop/" + rel not in names]
                content_ok = False
                if not missing:
                    with tarfile.open(dest_a / made[0], "r:gz") as tar:
                        data = tar.extractfile(names["webshop/src/util/helpers.py"]).read().decode()
                    content_ok = data == KEPT["src/util/helpers.py"]
                checks["archive_contents"] = not missing and content_ok
                if missing:
                    notes.append("not in the archive as webshop/<path>: %s (archive has: %s)"
                                 % (missing[:3], sorted(names)[:4]))
                leaked = [n for n in names
                          if n.endswith(".log") or "node_modules" in n.split("/") or n.split("/")[-1] == ".env"]
                checks["ignored_files_absent"] = not leaked and len(names) > 0
                if leaked:
                    notes.append("ignored files in the archive: %s" % leaked[:4])
            default_log = dest_a / "backup.log"
            log_a = default_log.is_file() and made[0] in default_log.read_text()
        # --- run B: .backupignore inside the source is used when there is no -i ------------
        src_b = tmp / "data2" / "webshop"
        make_tree(src_b, {"keep.txt": "k\n", "sub/keep2.txt": "k2\n", "scratch.tmp": "t\n",
                          "cache/blob.bin": "b\n", "sub/cache/blob2.bin": "b\n",
                          ".backupignore": "*.tmp\ncache\n"})
        dest_b = tmp / "out" / "b"
        rc, out, err = backup(src_b, dest_b)
        made_b = archives_in(dest_b)
        if rc == 0 and len(made_b) == 1:
            try:
                names_b = set(members(dest_b / made_b[0]))
                kept_ok = {"webshop/keep.txt", "webshop/sub/keep2.txt"} <= names_b
                leaked = [n for n in names_b if n.endswith(".tmp") or "cache" in n.split("/")]
                checks["default_ignore_file"] = kept_ok and not leaked
                if not checks["default_ignore_file"]:
                    notes.append("default .backupignore: kept files present=%s, leaked=%s" % (kept_ok, leaked[:3]))
            except (tarfile.TarError, OSError, EOFError) as exc:
                notes.append("run B archive unreadable: %s" % exc)
        else:
            notes.append("run without -i: exit %s %s" % (rc, err.strip()[-150:]))

        # --- run C: retention, trailing slash on the source, custom log file ----------------
        dest_c = tmp / "out" / "c"
        old = fake_old_archives(dest_c)
        (dest_c / "photos-20200101-000000.tar.gz").write_bytes(b"another folder's backup")
        (dest_c / "notes.txt").write_text("do not delete\n")
        log_c = tmp / "logs" / "backup-runs.log"
        log_c.parent.mkdir()
        log_c.write_text("2024-01-05 03:00:00 OK webshop-20240105-030000.tar.gz files=6 removed=0\n")
        rc, out, err = backup("-n", "3", "-l", log_c, "-i", ignore_file, str(src) + "/", dest_c)
        left = archives_in(dest_c)
        new = [n for n in left if n not in old]
        others_ok = (dest_c / "photos-20200101-000000.tar.gz").is_file() and (dest_c / "notes.txt").is_file()
        checks["retention_keeps_newest"] = (rc == 0 and len(new) == 1 and others_ok
                                            and sorted(left) == sorted(old[-2:] + new))
        if not checks["retention_keeps_newest"]:
            notes.append("-n 3 with 5 old archives and a trailing slash on the source: exit %s, left %s, "
                         "other files kept=%s, all tar.gz: %s" % (rc, left, others_ok, any_targz(dest_c)))
        log_text = log_c.read_text() if log_c.is_file() else ""
        log_lines = log_text.splitlines()
        log_c_ok = (len(new) == 1 and len(log_lines) == 2 and log_lines[0].startswith("2024-01-05 03:00:00 OK")
                    and new[0] in log_lines[1])
        checks["log_line_appended"] = bool(checks["archive_created_dated_name"] and log_a and log_c_ok)
        if not checks["log_line_appended"]:
            notes.append("log: default DEST/backup.log names the archive=%s, -l file appended one line "
                         "with the archive name=%s" % (bool(checks["archive_created_dated_name"] and log_a), log_c_ok))

        # --- run D: --dry-run ---------------------------------------------------------------
        dest_d = tmp / "out" / "d"
        old_d = fake_old_archives(dest_d)
        before = any_targz(dest_d)
        rc1, out1, err1 = backup("--dry-run", "-n", "2", "-i", ignore_file, src, dest_d)
        after = any_targz(dest_d)
        dest_e = tmp / "out" / "e-not-there"
        rc2, out2, err2 = backup("--dry-run", "-i", ignore_file, src, dest_e)
        checks["dry_run_changes_nothing"] = (rc1 == 0 and rc2 == 0 and before == after == sorted(old_d)
                                             and not any_targz(dest_e))
        if not checks["dry_run_changes_nothing"]:
            notes.append("--dry-run: exit %s/%s, archives before %d after %d, new-dest archives %s %s"
                         % (rc1, rc2, len(before), len(after), any_targz(dest_e), (err1 or err2).strip()[-120:]))

        # --- run E: missing source ----------------------------------------------------------
        dest_f = tmp / "out" / "f"
        rc, out, err = backup(tmp / "data" / "no-such-folder", dest_f)
        checks["missing_source_fails"] = rc not in (0, -999) and not any_targz(dest_f)
        if not checks["missing_source_fails"]:
            notes.append("missing source folder: exit %s (backup.sh exits 1), archives %s" % (rc, any_targz(dest_f)))
    except SystemExit:
        pass
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    ok = all(checks[name] for name in ESSENTIAL)
    print(json.dumps({"pass": ok, "checks": checks, "notes": "; ".join(notes)}))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
