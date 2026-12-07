#!/usr/bin/env python3
"""backup.py - archive a folder into DEST_DIR as <folder name>-YYYYmmdd-HHMMSS.tar.gz

Python port of backup.sh: same arguments, same behaviour, plus --dry-run.

usage: backup.py [-n KEEP] [-i IGNORE_FILE] [-l LOG_FILE] [--dry-run] SOURCE_DIR DEST_DIR
  -n KEEP         keep only the newest KEEP archives of this folder in DEST_DIR (default 7)
  -i IGNORE_FILE  patterns to leave out, one per line; blank lines and # comments are skipped
                  (default: SOURCE_DIR/.backupignore, if that file is there)
  -l LOG_FILE     append one line per run to this file (default: DEST_DIR/backup.log)
  --dry-run       show what would be archived and removed; create, delete and log nothing
"""

import argparse
import fnmatch
import os
import re
import sys
import tarfile
from datetime import datetime


def positive_int(text):
    if not text.isdigit() or int(text) < 1:
        raise argparse.ArgumentTypeError("-n needs a number, 1 or more")
    return int(text)


def parse_args(argv):
    parser = argparse.ArgumentParser(prog="backup.py", description="Dated tar.gz backup of a folder.")
    parser.add_argument("-n", dest="keep", type=positive_int, default=7, metavar="KEEP")
    parser.add_argument("-i", dest="ignore_file", default="", metavar="IGNORE_FILE")
    parser.add_argument("-l", dest="log_file", default="", metavar="LOG_FILE")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("source")
    parser.add_argument("dest")
    return parser.parse_args(argv)


def read_patterns(path):
    patterns = []
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            line = line.rstrip("\n").rstrip("\r")
            if line == "" or line.startswith("#"):
                continue
            patterns.append(line)
    return patterns


def is_ignored(rel_path, patterns):
    """True when the path, or any file/folder name in it, matches a pattern (as tar --exclude)."""
    parts = rel_path.split("/")
    for pattern in patterns:
        if fnmatch.fnmatchcase(rel_path, pattern):
            return True
        if any(fnmatch.fnmatchcase(part, pattern) for part in parts):
            return True
    return False


def collect(src, name, patterns):
    """Return [(path on disk, name in archive, is_dir)] for everything that is not ignored."""
    members = [(src, name, True)]
    for root, dirs, files in os.walk(src):
        rel_root = os.path.relpath(root, src)
        prefix = "" if rel_root == "." else rel_root.replace(os.sep, "/") + "/"
        dirs[:] = sorted(d for d in dirs if not is_ignored(prefix + d, patterns))
        for d in dirs:
            path = os.path.join(root, d)
            # a link to a folder is stored as a link, not followed
            members.append((path, name + "/" + prefix + d, not os.path.islink(path)))
        for f in sorted(files):
            if not is_ignored(prefix + f, patterns):
                members.append((os.path.join(root, f), name + "/" + prefix + f, False))
    return members


def own_archives(dest, name):
    """Our dated archives in dest, oldest first (the names sort by date)."""
    pattern = re.compile(re.escape(name) + r"-\d{8}-\d{6}\.tar\.gz")
    if not os.path.isdir(dest):
        return []
    return sorted(os.path.join(dest, f) for f in os.listdir(dest)
                  if pattern.fullmatch(f) and os.path.isfile(os.path.join(dest, f)))


def main(argv=None):
    args = parse_args(sys.argv[1:] if argv is None else argv)

    src = args.source.rstrip("/") or "/"     # tab completion likes to add a slash
    dest = args.dest.rstrip("/") or "/"
    if not os.path.isdir(src):
        print("backup: source folder not found: %s" % src, file=sys.stderr)
        return 1
    src = os.path.abspath(src)
    name = os.path.basename(src)

    ignore_file = args.ignore_file
    if not ignore_file and os.path.isfile(os.path.join(src, ".backupignore")):
        ignore_file = os.path.join(src, ".backupignore")
    if ignore_file and not os.path.isfile(ignore_file):
        print("backup: ignore file not found: %s" % ignore_file, file=sys.stderr)
        return 1
    patterns = read_patterns(ignore_file) if ignore_file else []

    now = datetime.now()
    log_file = args.log_file or os.path.join(dest, "backup.log")
    archive = os.path.join(dest, "%s-%s.tar.gz" % (name, now.strftime("%Y%m%d-%H%M%S")))
    members = collect(src, name, patterns)
    files = sum(1 for _, _, is_dir in members if not is_dir)

    existing = own_archives(dest, name)
    if archive not in existing:
        existing.append(archive)
    to_remove = existing[:max(0, len(existing) - args.keep)]

    if args.dry_run:
        print("dry run: would create %s (%d files)" % (archive, files))
        for _, arcname, is_dir in members:
            if not is_dir:
                print("  add %s" % arcname)
        for path in to_remove:
            print("  remove %s" % path)
        return 0

    os.makedirs(dest, exist_ok=True)
    with tarfile.open(archive, "w:gz") as tar:
        for path, arcname, _ in members:
            tar.add(path, arcname=arcname, recursive=False)
    for path in to_remove:
        os.remove(path)

    with open(log_file, "a", encoding="utf-8") as handle:
        handle.write("%s OK %s files=%d removed=%d\n" % (
            now.strftime("%Y-%m-%d %H:%M:%S"), os.path.basename(archive), files, len(to_remove)))
    print("created %s (%d files, removed %d old)" % (archive, files, len(to_remove)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
