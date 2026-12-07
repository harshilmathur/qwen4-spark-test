#!/usr/bin/env python3
# inventory.py - stock report for the warehouse team
#
# usage: python3 inventory.py data.json
#
# Grew over time. Reads the nightly JSON export from the stock system and prints the
# morning report (items, categories, reorder list, stale stock, ABC classes, totals).

import sys
import json
import math
from datetime import date

STALE_DAYS = 180
REORDER_FACTOR = 2
DEFAULT_PACK = 1
DEFAULT_REORDER_LEVEL = 0
ABC_A = 80.0
ABC_B = 95.0
NAME_WIDTH = 24
LINE = "-" * 78

items = []          # cleaned item records
skipped = []        # (position, reason)
merged = 0          # how many duplicate sku rows were merged


def money(x):
    # 1234.5 -> 1,234.50
    return "{:,.2f}".format(x)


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
    global merged
    try:
        f = open(path)
    except OSError as e:
        sys.stderr.write("inventory: cannot read %s: %s\n" % (path, e.strerror))
        sys.exit(1)
    try:
        data = json.load(f)
    except ValueError as e:
        sys.stderr.write("inventory: %s is not valid JSON: %s\n" % (path, e))
        sys.exit(1)
    finally:
        f.close()
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        sys.stderr.write("inventory: %s has no item list\n" % path)
        sys.exit(1)

    as_of = to_date(data.get("as_of"))
    if as_of is None:
        sys.stderr.write("inventory: %s has no valid as_of date\n" % path)
        sys.exit(1)

    by_sku = {}
    pos = 0
    for raw in data["items"]:
        pos += 1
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
        name = str(raw.get("name") or "").strip()
        if name == "":
            name = "(no name)"
        category = str(raw.get("category") or "").strip().lower()
        if category == "":
            category = "uncategorised"
        supplier = str(raw.get("supplier") or "").strip()
        if supplier == "":
            supplier = "(unknown supplier)"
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
            "name": name,
            "category": category,
            "qty": qty,
            "unit_cost": round(cost, 2),
            "reorder_level": int(level),
            "pack_size": int(pack),
            "supplier": supplier,
            "last_restock": restock,
        }
        by_sku[sku] = rec
        items.append(rec)

    return data, as_of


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


def main():
    if len(sys.argv) != 2:
        sys.stderr.write("usage: python3 inventory.py data.json\n")
        sys.exit(2)
    data, as_of = load(sys.argv[1])

    warehouse = str(data.get("warehouse") or "Warehouse")
    currency = str(data.get("currency") or "USD")

    print("STOCK REPORT - %s" % warehouse)
    print("As of %s (%s)" % (as_of.isoformat(), currency))
    print("=" * 78)
    print()

    # ---- item table -------------------------------------------------------
    items.sort(key=lambda it: (it["category"], it["sku"]))
    total_units = 0
    total_value = 0.0
    low = 0
    out = 0
    for it in items:
        it["value"] = round(it["qty"] * it["unit_cost"], 2)
        it["flags"] = flags_for(it, as_of)
        total_units += it["qty"]
        total_value += it["value"]
        if "LOW" in it["flags"]:
            low += 1
        if "OUT" in it["flags"]:
            out += 1
    total_value = round(total_value, 2)

    print("ITEMS")
    print("%-10s %-*s %-14s %6s %10s %12s  %s" % ("SKU", NAME_WIDTH, "NAME", "CATEGORY", "QTY", "COST", "VALUE", "FLAGS"))
    print(LINE)
    if not items:
        print("(no items)")
    for it in items:
        name = it["name"]
        if len(name) > NAME_WIDTH:
            name = name[:NAME_WIDTH - 3] + "..."
        cat = it["category"]
        if len(cat) > 14:
            cat = cat[:14]
        print("%-10s %-*s %-14s %6d %10s %12s  %s" % (
            it["sku"], NAME_WIDTH, name, cat, it["qty"], money(it["unit_cost"]), money(it["value"]),
            ",".join(it["flags"])))
    print()

    # ---- categories -------------------------------------------------------
    cats = {}
    for it in items:
        c = cats.setdefault(it["category"], {"count": 0, "units": 0, "value": 0.0})
        c["count"] += 1
        c["units"] += it["qty"]
        c["value"] += it["value"]
    print("CATEGORIES")
    print("%-14s %6s %8s %12s %7s" % ("CATEGORY", "ITEMS", "UNITS", "VALUE", "SHARE"))
    print(LINE)
    # biggest value first, name breaks ties
    for cname in sorted(cats, key=lambda n: (-round(cats[n]["value"], 2), n)):
        c = cats[cname]
        c["value"] = round(c["value"], 2)
        if total_value > 0:
            share = c["value"] * 100.0 / total_value
        else:
            share = 0.0
        print("%-14s %6d %8d %12s %6.1f%%" % (cname[:14], c["count"], c["units"], money(c["value"]), share))
    print()

    # ---- suppliers --------------------------------------------------------
    sups = {}
    for it in items:
        s = sups.setdefault(it["supplier"], {"count": 0, "value": 0.0, "low": 0})
        s["count"] += 1
        s["value"] += it["value"]
        if "LOW" in it["flags"] or "OUT" in it["flags"]:
            s["low"] += 1
    print("SUPPLIERS")
    print("%-28s %6s %12s %10s" % ("SUPPLIER", "ITEMS", "VALUE", "LOW/OUT"))
    print(LINE)
    for sname in sorted(sups, key=lambda n: n.lower()):
        s = sups[sname]
        s["value"] = round(s["value"], 2)
        label = sname
        if len(label) > 28:
            label = label[:25] + "..."
        print("%-28s %6d %12s %10d" % (label, s["count"], money(s["value"]), s["low"]))
    print()

    # ---- reorder list -----------------------------------------------------
    # order up to REORDER_FACTOR x reorder level, in whole packs, never less than one pack.
    # items with reorder level 0 are not managed and never show up here.
    reorder = {}
    reorder_total = 0.0
    reorder_lines = 0
    for it in items:
        if it["reorder_level"] <= 0:
            continue
        if it["qty"] > it["reorder_level"]:
            continue
        want = it["reorder_level"] * REORDER_FACTOR - it["qty"]
        packs = int(math.ceil(want / float(it["pack_size"])))
        if packs < 1:
            packs = 1
        order_qty = packs * it["pack_size"]
        cost = round(order_qty * it["unit_cost"], 2)
        reorder.setdefault(it["supplier"], []).append((it, order_qty, cost))
        reorder_total += cost
        reorder_lines += 1
    reorder_total = round(reorder_total, 2)
    print("REORDER")
    print(LINE)
    if reorder_lines == 0:
        print("Nothing to reorder.")
    else:
        for supplier in sorted(reorder, key=lambda s: s.lower()):
            sub = 0.0
            print("%s" % supplier)
            for it, order_qty, cost in reorder[supplier]:
                sub += cost
                print("  %-10s %-*s have %5d  order %5d  %12s" % (
                    it["sku"], NAME_WIDTH, it["name"][:NAME_WIDTH], it["qty"], order_qty, money(cost)))
            print("  %-10s %-*s %35s" % ("", NAME_WIDTH, "subtotal", money(round(sub, 2))))
        print("Reorder total: %s %s (%d lines)" % (money(reorder_total), currency, reorder_lines))
    print()

    # ---- stale stock ------------------------------------------------------
    stale = [it for it in items if "STALE" in it["flags"]]
    stale.sort(key=lambda it: (it["last_restock"], it["sku"]))
    stale_value = 0.0
    print("STALE STOCK (no restock for more than %d days)" % STALE_DAYS)
    print(LINE)
    if not stale:
        print("None.")
    for it in stale:
        days = (as_of - it["last_restock"]).days
        stale_value += it["value"]
        print("%-10s %-*s last restock %s (%4d days) %12s" % (
            it["sku"], NAME_WIDTH, it["name"][:NAME_WIDTH], it["last_restock"].isoformat(), days, money(it["value"])))
    stale_value = round(stale_value, 2)
    if stale:
        print("Stale value: %s %s" % (money(stale_value), currency))
    print()

    # ---- ABC classes ------------------------------------------------------
    # A = the items that make the first 80% of the stock value, B up to 95%, C the rest
    ranked = sorted(items, key=lambda it: (-it["value"], it["sku"]))
    abc = {"A": [], "B": [], "C": []}
    running = 0.0
    for it in ranked:
        if total_value > 0:
            before = running * 100.0 / total_value
        else:
            before = 100.0
        running += it["value"]
        if before < ABC_A:
            cls = "A"
        elif before < ABC_B:
            cls = "B"
        else:
            cls = "C"
        it["abc"] = cls
        abc[cls].append(it)
    print("ABC CLASSES")
    print(LINE)
    for cls in ("A", "B", "C"):
        v = round(sum(it["value"] for it in abc[cls]), 2)
        if total_value > 0:
            pct = v * 100.0 / total_value
        else:
            pct = 0.0
        skus = ", ".join(it["sku"] for it in abc[cls][:6])
        if len(abc[cls]) > 6:
            skus += ", +%d more" % (len(abc[cls]) - 6)
        print("%s  %3d items %12s %6.1f%%  %s" % (cls, len(abc[cls]), money(v), pct, skus))
    print()

    # ---- totals -----------------------------------------------------------
    print("TOTALS")
    print(LINE)
    print("Items:        %d" % len(items))
    print("Units:        %d" % total_units)
    print("Stock value:  %s %s" % (money(total_value), currency))
    print("Low stock:    %d" % low)
    print("Out of stock: %d" % out)
    if merged:
        print("Merged duplicate rows: %d" % merged)
    if skipped:
        print("Skipped rows: %d" % len(skipped))
        for pos, reason in skipped:
            print("  row %d: %s" % (pos, reason))


if __name__ == "__main__":
    main()
