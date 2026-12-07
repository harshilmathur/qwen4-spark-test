"""Read the nightly JSON export and clean the item rows. No printing here."""

import json
from datetime import date

DEFAULT_PACK = 1
DEFAULT_REORDER_LEVEL = 0


class LoadError(Exception):
    """The export cannot be used at all (missing file, bad JSON, no items, no date)."""


def to_number(raw):
    # the export is hand-edited sometimes: "4.50", "$4.50", "1,200", 4.5 all happen
    if isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        return float(raw)
    if isinstance(raw, str):
        s = raw.strip().replace("$", "").replace(",", "")
        if s == "":
            return None
        try:
            return float(s)
        except ValueError:
            return None
    return None


def to_date(raw):
    if not isinstance(raw, str):
        return None
    parts = raw.strip().split("-")
    if len(parts) != 3:
        return None
    try:
        return date(int(parts[0]), int(parts[1]), int(parts[2]))
    except ValueError:
        return None


def load(path):
    """Return a dict: warehouse, currency, as_of, items, skipped [(row, reason)], merged."""
    try:
        f = open(path)
    except OSError as e:
        raise LoadError("cannot read %s: %s" % (path, e.strerror))
    try:
        data = json.load(f)
    except ValueError as e:
        raise LoadError("%s is not valid JSON: %s" % (path, e))
    finally:
        f.close()
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        raise LoadError("%s has no item list" % path)
    as_of = to_date(data.get("as_of"))
    if as_of is None:
        raise LoadError("%s has no valid as_of date" % path)

    items, skipped, merged = clean_items(data["items"])
    return {
        "warehouse": str(data.get("warehouse") or "Warehouse"),
        "currency": str(data.get("currency") or "USD"),
        "as_of": as_of,
        "items": items,
        "skipped": skipped,
        "merged": merged,
    }


def clean_items(rows):
    items = []
    skipped = []
    merged = 0
    by_sku = {}
    for pos, raw in enumerate(rows, 1):
        if not isinstance(raw, dict):
            skipped.append((pos, "not an object"))
            continue
        sku = str(raw.get("sku") or "").strip().upper()
        if sku == "":
            skipped.append((pos, "missing sku"))
            continue
        qty = to_number(raw.get("qty"))
        if qty is None or qty != int(qty):
            skipped.append((pos, "bad quantity for %s" % sku))
            continue
        qty = int(qty)
        if qty < 0:
            skipped.append((pos, "negative quantity for %s" % sku))
            continue
        cost = to_number(raw.get("unit_cost"))
        if cost is None or cost < 0:
            skipped.append((pos, "bad unit cost for %s" % sku))
            continue
        level = to_number(raw.get("reorder_level"))
        if level is None or level < 0:
            level = DEFAULT_REORDER_LEVEL
        pack = to_number(raw.get("pack_size"))
        if pack is None or pack < 1:
            pack = DEFAULT_PACK
        restock = to_date(raw.get("last_restock"))

        if sku in by_sku:
            # same sku twice in the export: two bins of the same thing. add the
            # quantities, keep the first row's details, keep the newest restock date
            old = by_sku[sku]
            old["qty"] += qty
            if restock is not None and (old["last_restock"] is None or restock > old["last_restock"]):
                old["last_restock"] = restock
            merged += 1
            continue

        rec = {
            "sku": sku,
            "name": str(raw.get("name") or "").strip() or "(no name)",
            "category": str(raw.get("category") or "").strip().lower() or "uncategorised",
            "qty": qty,
            "unit_cost": round(cost, 2),
            "reorder_level": int(level),
            "pack_size": int(pack),
            "supplier": str(raw.get("supplier") or "").strip() or "(unknown supplier)",
            "last_restock": restock,
        }
        by_sku[sku] = rec
        items.append(rec)
    return items, skipped, merged
