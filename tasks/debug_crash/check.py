#!/usr/bin/env python3
"""Check for the debug_crash task: python3 check.py <workspace_dir>

Runs logsummary.py from a temp copy of the workspace on (1) the supplied
app.log (the original from seed/, so an edited log does not help) and (2) a
second log of the same shape that this check generates. The numbers come from
the script's existing `--json` output. The truth is computed here.

Lines with a missing field are never ERROR lines, so a fix may skip them or
count them: the check accepts both for the line count.
"""
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

TIMEOUT = 60
HERE = Path(__file__).resolve().parent
SEED_LOG = HERE / "seed" / "app.log"

INFO_MESSAGES = {
    "api": ["GET /orders 200 {n}ms", "GET /orders/{n} 200 9ms", "POST /orders 201 {n}ms", "GET /health 200 1ms"],
    "auth": ["login ok user={n}", "token refreshed user={n}", "logout user={n}"],
    "billing": ["invoice {n} sent", "payment {n} captured", "retry queue empty"],
    "worker": ["job {n} started", "job {n} finished in 3.2s", "queue depth {n}"],
}
WARN_MESSAGES = {
    "api": ["slow request GET /reports {n}ms", "rate limit near for key {n}"],
    "auth": ["failed login user={n}", "password reset requested user={n}"],
    "billing": ["card declined payment {n}", "webhook retry {n}"],
    "worker": ["job {n} retry 1 of 3", "queue depth {n} above soft limit"],
}
ERROR_MESSAGES = {
    "api": ["GET /orders/{n} 500 upstream timeout", "POST /orders 500 db connection lost"],
    "auth": ["ldap bind failed: timeout", "session store unreachable"],
    "billing": ["payment {n} failed: gateway 502", "invoice {n} render failed"],
    "worker": ["job {n} failed: out of memory", "job {n} failed: exit status 137"],
}
# These lines come from the host, with no service name: one field is missing.
HOST_MESSAGES = [("WARN", "clock skew detected, resyncing"), ("INFO", "log rotated, previous file app.log.1"),
                 ("WARN", "disk usage on /var at 81%"), ("INFO", "config reloaded")]


def generate_log(seed, start, entries=320, host_lines=3):
    """Log text of the same shape as the supplied app.log. Deterministic for a seed.

    - most services: ISO timestamp with offset, upper-case level
    - worker: lower-case level names
    - cron: timestamp with a space and no offset (UTC), every 30 minutes
    - a few host lines with no service field (never ERROR)
    """
    rng = random.Random(seed)
    rows = []
    moment = start
    for _ in range(entries):
        moment += timedelta(seconds=rng.randint(20, 140))
        service = rng.choices(["api", "auth", "billing", "worker"], [45, 15, 15, 25])[0]
        level = rng.choices(["INFO", "WARN", "ERROR", "DEBUG"], [62, 14, 16, 8])[0]
        if level == "ERROR":
            message = rng.choice(ERROR_MESSAGES[service])
        elif level == "WARN":
            message = rng.choice(WARN_MESSAGES[service])
        else:
            message = rng.choice(INFO_MESSAGES[service])
        message = message.format(n=rng.randint(100, 9999))
        shown_level = level.lower() if service == "worker" else level
        rows.append((moment, f"{moment.isoformat()} | {shown_level} | {service} | {message}"))
    end = moment
    # cron: naive timestamps
    tick = start + timedelta(seconds=1)
    run = 0
    while tick < end:
        run += 1
        stamp = tick.strftime("%Y-%m-%d %H:%M:%S")
        if rng.random() < 0.3:
            rows.append((tick, f"{stamp} | ERROR | cron | backup run {run} failed: rsync exit 23"))
        else:
            rows.append((tick, f"{stamp} | INFO | cron | backup run {run} ok"))
        tick += timedelta(minutes=30)
    # host lines, in the second half of the file
    span = (end - start).total_seconds()
    for level, message in rng.sample(HOST_MESSAGES, host_lines):
        at = start + timedelta(seconds=int(span * rng.uniform(0.3, 0.95)))
        rows.append((at, f"{at.isoformat()} | {level} | {message}"))
    rows.sort(key=lambda row: row[0])
    return "\n".join(text for _, text in rows) + "\n"


def truth_from_log(text):
    full = 0
    short = 0
    errors = Counter()
    for line in text.splitlines():
        if not line.strip():
            continue
        parts = [p.strip() for p in line.split("|", 3)]
        if len(parts) < 4:
            short += 1
            continue
        full += 1
        if parts[1].upper() == "ERROR":
            errors[parts[2]] += 1
    return {"full": full, "short": short, "errors": sum(errors.values()), "by_service": dict(errors)}


def run_script(work, log_name, *extra):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    try:
        proc = subprocess.run([sys.executable, "logsummary.py", log_name, *extra], cwd=work, env=env,
                              capture_output=True, text=True, timeout=TIMEOUT, stdin=subprocess.DEVNULL)
        return proc.returncode, proc.stdout, proc.stderr
    except subprocess.TimeoutExpired:
        return 124, "", "timeout"


def evaluate(work, log_name, truth):
    """Returns (runs_clean, errors_ok, by_service_ok, lines_ok, note)."""
    rc_text, out_text, err_text = run_script(work, log_name)
    rc_json, out_json, err_json = run_script(work, log_name, "--json")
    runs = (rc_text == 0 and rc_json == 0 and out_text.strip() != ""
            and "Traceback" not in err_text + err_json)
    note = ""
    if not runs:
        note = (err_text or err_json).strip().splitlines()[-1:] or ["no output"]
        note = f"{log_name}: {note[0][:160]}"
    try:
        summary = json.loads(out_json)
    except ValueError:
        return False, False, False, False, note or f"{log_name}: --json output is not JSON"
    if not isinstance(summary, dict):
        return False, False, False, False, f"{log_name}: --json output is not an object"
    errors_ok = summary.get("errors") == truth["errors"]
    got = {}
    by_service = summary.get("errors_by_service")
    if isinstance(by_service, dict):
        for name, count in by_service.items():
            key = str(name).strip().lower()
            got[key] = got.get(key, 0) + (count if isinstance(count, int) else 0)
    by_service_ok = {k: v for k, v in got.items() if v} == truth["by_service"]
    lines = summary.get("lines")
    lines_ok = isinstance(lines, int) and truth["full"] <= lines <= truth["full"] + truth["short"]
    if not (errors_ok and by_service_ok and lines_ok) and not note:
        note = (f"{log_name}: errors {summary.get('errors')} (want {truth['errors']}), "
                f"lines {lines} (want {truth['full']}..{truth['full'] + truth['short']})")
    return runs, errors_ok, by_service_ok, lines_ok, note


def main():
    workspace = Path(sys.argv[1]).resolve()
    checks = {"supplied_log_runs": False, "supplied_error_count": False, "supplied_errors_by_service": False,
              "supplied_line_count": False, "second_log_runs": False, "second_log_error_count": False,
              "second_log_line_count": False}
    notes = []
    supplied = SEED_LOG.read_text(encoding="utf-8")
    second = generate_log(4242, datetime(2026, 11, 9, 22, 40, 0, tzinfo=timezone.utc), entries=450, host_lines=4)
    with tempfile.TemporaryDirectory(prefix="debug_crash_") as tmp:
        work = Path(tmp) / "work"
        shutil.copytree(workspace, work, ignore=shutil.ignore_patterns("__pycache__", ".git"))
        if not (work / "logsummary.py").is_file():
            notes.append("logsummary.py not found")
        else:
            (work / "app.log").write_text(supplied, encoding="utf-8")
            (work / "node7-app.log").write_text(second, encoding="utf-8")
            runs, errors_ok, by_service_ok, lines_ok, note = evaluate(work, "app.log", truth_from_log(supplied))
            checks["supplied_log_runs"] = runs
            checks["supplied_error_count"] = errors_ok
            checks["supplied_errors_by_service"] = by_service_ok
            checks["supplied_line_count"] = lines_ok
            if note:
                notes.append(note)
            runs, errors_ok, by_service_ok, lines_ok, note = evaluate(
                work, "node7-app.log", truth_from_log(second))
            checks["second_log_runs"] = runs
            checks["second_log_error_count"] = errors_ok and by_service_ok
            checks["second_log_line_count"] = lines_ok
            if note:
                notes.append(note)

    ok = all(checks.values())
    print(json.dumps({"pass": ok, "checks": checks, "notes": "; ".join(notes)}))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
