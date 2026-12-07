#!/usr/bin/env python3
# inventory.py - stock report for the warehouse team
#
# usage: python3 inventory.py data.json [--json]
#
# Thin entry point. The code lives in the stockreport package:
#   stockreport/loader.py   read and clean the JSON export
#   stockreport/rules.py    business rules (flags, reorder, stale, ABC, totals)
#   stockreport/text.py     the plain-text morning report
#   stockreport/jsonout.py  the same data as JSON
#   stockreport/cli.py      command line handling

from stockreport.cli import main

if __name__ == "__main__":
    main()
