#!/usr/bin/env python3
"""Summarise an application log.

    python3 logsummary.py app.log            # text summary
    python3 logsummary.py app.log --json     # same numbers as JSON
    python3 logsummary.py app.log --top 3    # only the 3 noisiest services

Log lines look like this:

    2026-11-03T08:15:02+00:00 | INFO | api | GET /orders 200 12ms
"""
import argparse
import json
import sys
from collections import Counter
from datetime import datetime

TS_FORMAT = "%Y-%m-%dT%H:%M:%S%z"


def parse_line(line):
    """Split one log line into its fields."""
    ts_text, level, service, message = [part.strip() for part in line.split("|", 3)]
    return {
        "ts": datetime.strptime(ts_text, TS_FORMAT),
        "level": level,
        "service": service,
        "message": message,
    }


def summarise(path):
    """Read the log and count lines, levels and errors."""
    lines = 0
    levels = Counter()
    errors_by_service = Counter()
    errors_by_hour = Counter()
    first = last = None
    with open(path, encoding="utf-8") as handle:
        for raw in handle:
            if not raw.strip():
                continue
            entry = parse_line(raw)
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
