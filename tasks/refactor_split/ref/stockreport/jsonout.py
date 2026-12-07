"""The report data as JSON (python3 inventory.py data.json --json)."""

import json
from datetime import date


def _default(value):
    if isinstance(value, date):
        return value.isoformat()
    raise TypeError("cannot serialise %r" % (value,))


def render_json(report):
    data = dict(report)
    for g in data["categories"] + data["abc"]:
        g["share"] = round(g["share"], 1)
    return json.dumps(data, indent=2, default=_default)
