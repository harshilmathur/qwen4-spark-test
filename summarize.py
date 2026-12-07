#!/usr/bin/env python3
"""Print a results table from the CSV files in results/ (one row per arm)."""
import csv, glob, os, statistics as st, sys

HERE = os.path.dirname(os.path.abspath(__file__))
for f in sorted(glob.glob(os.path.join(HERE, sys.argv[1] if len(sys.argv) > 1 else "results", "*-agent.csv"))):
    rows = list(csv.DictReader(open(f)))
    if not rows:
        continue
    wall = [float(r["wall_s"]) for r in rows]
    fails = [f'{r["task"]} r{r["repeat"]} ({r["status"]}, {r["checks_ok"]}/{r["checks_n"]})'
             for r in rows if r["passed"] != "1" or r["status"] != "ok"]
    print(f'{rows[0]["arm"]:22s} {sum(int(r["passed"]) for r in rows):2d}/{len(rows):<2d} '
          f'median {st.median(wall):5.0f} s  total {sum(wall) / 60:5.0f} min  '
          f'tools {sum(int(r["tool_calls"] or 0) for r in rows):4d}  {os.path.basename(f)}')
    for x in fails:
        print("    not clean:", x)
