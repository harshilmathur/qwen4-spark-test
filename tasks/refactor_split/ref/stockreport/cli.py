"""Command line: python3 inventory.py data.json [--json]"""

import sys

from .loader import LoadError, load
from .rules import build_report
from .text import render_text
from .jsonout import render_json

USAGE = "usage: python3 inventory.py data.json [--json]\n"


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    as_json = "--json" in args
    paths = [a for a in args if a != "--json"]
    if len(paths) != 1 or paths[0].startswith("--"):
        sys.stderr.write(USAGE)
        sys.exit(2)
    try:
        export = load(paths[0])
    except LoadError as e:
        sys.stderr.write("inventory: %s\n" % e)
        sys.exit(1)
    report = build_report(export)
    if as_json:
        sys.stdout.write(render_json(report) + "\n")
    else:
        sys.stdout.write(render_text(report))
