"""Business rules: flags, values, categories, suppliers, reorder list, stale stock, ABC classes.

build_report() takes the cleaned export and returns plain data. It prints nothing.
"""

import math

STALE_DAYS = 180
REORDER_FACTOR = 2
ABC_A = 80.0
ABC_B = 95.0


def flags_for(it, as_of):
    fl = []
    if it["qty"] == 0:
        fl.append("OUT")
    elif it["qty"] <= it["reorder_level"]:
        fl.append("LOW")
    if it["qty"] > 0 and it["last_restock"] is not None:
        if (as_of - it["last_restock"]).days > STALE_DAYS:
            fl.append("STALE")
    return fl


def percent(part, whole):
    return part * 100.0 / whole if whole > 0 else 0.0


def build_report(export):
    as_of = export["as_of"]
    items = sorted(export["items"], key=lambda it: (it["category"], it["sku"]))

    total_units = 0
    total_value = 0.0
    for it in items:
        it["value"] = round(it["qty"] * it["unit_cost"], 2)
        it["flags"] = flags_for(it, as_of)
        total_units += it["qty"]
        total_value += it["value"]
    total_value = round(total_value, 2)

    report = {
        "warehouse": export["warehouse"],
        "currency": export["currency"],
        "as_of": as_of,
        "stale_days": STALE_DAYS,
        "items": items,
        "categories": categories(items, total_value),
        "suppliers": suppliers(items),
        "reorder": reorder(items),
        "stale": stale(items, as_of),
        "abc": abc_classes(items, total_value),
        "totals": {
            "items": len(items),
            "units": total_units,
            "stock_value": total_value,
            "low_stock": sum(1 for it in items if "LOW" in it["flags"]),
            "out_of_stock": sum(1 for it in items if "OUT" in it["flags"]),
            "merged_rows": export["merged"],
            "skipped_rows": [{"row": pos, "reason": reason} for pos, reason in export["skipped"]],
        },
    }
    return report


def categories(items, total_value):
    cats = {}
    for it in items:
        c = cats.setdefault(it["category"], {"count": 0, "units": 0, "value": 0.0})
        c["count"] += 1
        c["units"] += it["qty"]
        c["value"] += it["value"]
    out = []
    # biggest value first, name breaks ties
    for name in sorted(cats, key=lambda n: (-round(cats[n]["value"], 2), n)):
        c = cats[name]
        value = round(c["value"], 2)
        out.append({"category": name, "items": c["count"], "units": c["units"], "value": value,
                    "share": percent(value, total_value)})
    return out


def suppliers(items):
    sups = {}
    for it in items:
        s = sups.setdefault(it["supplier"], {"count": 0, "value": 0.0, "low": 0})
        s["count"] += 1
        s["value"] += it["value"]
        if "LOW" in it["flags"] or "OUT" in it["flags"]:
            s["low"] += 1
    return [{"supplier": name, "items": sups[name]["count"], "value": round(sups[name]["value"], 2),
             "low_or_out": sups[name]["low"]}
            for name in sorted(sups, key=lambda n: n.lower())]


def reorder(items):
    # order up to REORDER_FACTOR x reorder level, in whole packs, never less than one pack.
    # items with reorder level 0 are not managed and never show up here.
    groups = {}
    total = 0.0
    lines = 0
    for it in items:
        if it["reorder_level"] <= 0 or it["qty"] > it["reorder_level"]:
            continue
        want = it["reorder_level"] * REORDER_FACTOR - it["qty"]
        packs = max(1, int(math.ceil(want / float(it["pack_size"]))))
        order_qty = packs * it["pack_size"]
        cost = round(order_qty * it["unit_cost"], 2)
        groups.setdefault(it["supplier"], []).append(
            {"sku": it["sku"], "name": it["name"], "have": it["qty"], "order": order_qty, "cost": cost})
        total += cost
        lines += 1
    by_supplier = []
    for supplier in sorted(groups, key=lambda s: s.lower()):
        sub = 0.0
        for line in groups[supplier]:
            sub += line["cost"]
        by_supplier.append({"supplier": supplier, "lines": groups[supplier], "subtotal": round(sub, 2)})
    return {"suppliers": by_supplier, "total": round(total, 2), "lines": lines}


def stale(items, as_of):
    rows = [it for it in items if "STALE" in it["flags"]]
    rows.sort(key=lambda it: (it["last_restock"], it["sku"]))
    value = 0.0
    out = []
    for it in rows:
        value += it["value"]
        out.append({"sku": it["sku"], "name": it["name"], "last_restock": it["last_restock"],
                    "days": (as_of - it["last_restock"]).days, "value": it["value"]})
    return {"items": out, "value": round(value, 2)}


def abc_classes(items, total_value):
    # A = the items that make the first 80% of the stock value, B up to 95%, C the rest
    ranked = sorted(items, key=lambda it: (-it["value"], it["sku"]))
    groups = {"A": [], "B": [], "C": []}
    running = 0.0
    for it in ranked:
        before = running * 100.0 / total_value if total_value > 0 else 100.0
        running += it["value"]
        if before < ABC_A:
            cls = "A"
        elif before < ABC_B:
            cls = "B"
        else:
            cls = "C"
        it["abc"] = cls
        groups[cls].append(it)
    out = []
    for cls in ("A", "B", "C"):
        value = round(sum(it["value"] for it in groups[cls]), 2)
        out.append({"class": cls, "skus": [it["sku"] for it in groups[cls]], "value": value,
                    "share": percent(value, total_value)})
    return out
