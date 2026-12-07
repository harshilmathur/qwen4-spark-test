#!/usr/bin/env python3
"""Summarise an application log.

    python3 logsummary.py app.log            # text summary
    python3 logsummary.py app.log --json     # same numbers as JSON
    python3 logsummary.py app.log --top 3    # only the 3 noisiest services

Log lines look like this:

    2026-11-03T08:15:02+00:00 | INFO | api | GET /orders 200 12ms

Some services write the timestamp with a space and without an offset; those are
taken as UTC. Level names are compared without regard to case. Lines that do not
have all four fields are skipped and counted in "skipped".
"""
import argparse
import json
import sys
from collections import Counter
from datetime import datetime, timezone


def parse_timestamp(text):
    """ISO timestamp, "T" or space as separator. No offset means UTC."""
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment


def parse_line(line):
    """Split one log line into its fields. Returns None for a line that is not complete."""
    parts = [part.strip() for part in line.split("|", 3)]
    if len(parts) != 4:
        return None
    ts_text, level, service, message = parts
    try:
        moment = parse_timestamp(ts_text)
    except ValueError:
        return None
    return {
        "ts": moment,
        "level": level.upper(),
        "service": service,
        "message": message,
    }


def summarise(path):
    """Read the log and count lines, levels and errors."""
    lines = 0
    skipped = 0
    levels = Counter()
    errors_by_service = Counter()
    errors_by_hour = Counter()
    first = last = None
    with open(path, encoding="utf-8") as handle:
        for number, raw in enumerate(handle, start=1):
            if not raw.strip():
                continue
            entry = parse_line(raw)
            if entry is None:
                skipped += 1
                print(f"{path}:{number}: skipped, not a full log line: {raw.strip()[:80]}", file=sys.stderr)
                continue
            lines += 1
            levels[entry["level"]] += 1
            if entry["level"] == "ERROR":
                errors_by_service[entry["service"]] += 1
                errors_by_hour[entry["ts"].strftime("%H:00")] += 1
            if first is None or entry["ts"] < first:
                first = entry["ts"]
            if last is None or entry["ts"] > last:
                last = entry["ts"]
    return {
        "lines": lines,
        "skipped": skipped,
        "first": first.isoformat() if first else None,
        "last": last.isoformat() if last else None,
        "levels": dict(levels),
        "errors": sum(errors_by_service.values()),
        "errors_by_service": dict(errors_by_service),
        "errors_by_hour": dict(sorted(errors_by_hour.items())),
    }


def print_text(path, summary, top):
    print(f"log: {path}")
    print(f"lines: {summary['lines']}")
    if summary["skipped"]:
        print(f"skipped: {summary['skipped']} (not full log lines)")
    print(f"from: {summary['first']}")
    print(f"to:   {summary['last']}")
    print("levels: " + ", ".join(f"{name} {count}" for name, count in sorted(summary["levels"].items())))
    print(f"errors: {summary['errors']}")
    ranked = sorted(summary["errors_by_service"].items(), key=lambda item: (-item[1], item[0]))
    if top:
        ranked = ranked[:top]
    if ranked:
        print("errors by service:")
        for service, count in ranked:
            print(f"  {service:<10} {count}")
    if summary["errors_by_hour"]:
        hour, count = max(summary["errors_by_hour"].items(), key=lambda item: item[1])
        print(f"worst hour: {hour} ({count} errors)")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Summarise an application log")
    parser.add_argument("logfile")
    parser.add_argument("--json", action="store_true", help="print the summary as JSON")
    parser.add_argument("--top", type=int, default=0, help="show only the N services with most errors")
    args = parser.parse_args(argv)

    summary = summarise(args.logfile)
    if args.json:
        json.dump(summary, sys.stdout, indent=2)
        print()
    else:
        print_text(args.logfile, summary, args.top)
    return 0


if __name__ == "__main__":
    sys.exit(main())
