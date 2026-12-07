"""The plain-text morning report. Layout only: every number comes from rules.build_report()."""

NAME_WIDTH = 24
LINE = "-" * 78


def money(x):
    # 1234.5 -> 1,234.50
    return "{:,.2f}".format(x)


def render_text(r):
    out = []
    currency = r["currency"]
    out.append("STOCK REPORT - %s" % r["warehouse"])
    out.append("As of %s (%s)" % (r["as_of"].isoformat(), currency))
    out.append("=" * 78)
    out.append("")

    out.append("ITEMS")
    out.append("%-10s %-*s %-14s %6s %10s %12s  %s" % (
        "SKU", NAME_WIDTH, "NAME", "CATEGORY", "QTY", "COST", "VALUE", "FLAGS"))
    out.append(LINE)
    if not r["items"]:
        out.append("(no items)")
    for it in r["items"]:
        name = it["name"]
        if len(name) > NAME_WIDTH:
            name = name[:NAME_WIDTH - 3] + "..."
        out.append("%-10s %-*s %-14s %6d %10s %12s  %s" % (
            it["sku"], NAME_WIDTH, name, it["category"][:14], it["qty"], money(it["unit_cost"]),
            money(it["value"]), ",".join(it["flags"])))
    out.append("")

    out.append("CATEGORIES")
    out.append("%-14s %6s %8s %12s %7s" % ("CATEGORY", "ITEMS", "UNITS", "VALUE", "SHARE"))
    out.append(LINE)
    for c in r["categories"]:
        out.append("%-14s %6d %8d %12s %6.1f%%" % (
            c["category"][:14], c["items"], c["units"], money(c["value"]), c["share"]))
    out.append("")

    out.append("SUPPLIERS")
    out.append("%-28s %6s %12s %10s" % ("SUPPLIER", "ITEMS", "VALUE", "LOW/OUT"))
    out.append(LINE)
    for s in r["suppliers"]:
        label = s["supplier"]
        if len(label) > 28:
            label = label[:25] + "..."
        out.append("%-28s %6d %12s %10d" % (label, s["items"], money(s["value"]), s["low_or_out"]))
    out.append("")

    ro = r["reorder"]
    out.append("REORDER")
    out.append(LINE)
    if ro["lines"] == 0:
        out.append("Nothing to reorder.")
    else:
        for group in ro["suppliers"]:
            out.append("%s" % group["supplier"])
            for line in group["lines"]:
                out.append("  %-10s %-*s have %5d  order %5d  %12s" % (
                    line["sku"], NAME_WIDTH, line["name"][:NAME_WIDTH], line["have"], line["order"],
                    money(line["cost"])))
            out.append("  %-10s %-*s %35s" % ("", NAME_WIDTH, "subtotal", money(group["subtotal"])))
        out.append("Reorder total: %s %s (%d lines)" % (money(ro["total"]), currency, ro["lines"]))
    out.append("")

    st = r["stale"]
    out.append("STALE STOCK (no restock for more than %d days)" % r["stale_days"])
    out.append(LINE)
    if not st["items"]:
        out.append("None.")
    for it in st["items"]:
        out.append("%-10s %-*s last restock %s (%4d days) %12s" % (
            it["sku"], NAME_WIDTH, it["name"][:NAME_WIDTH], it["last_restock"].isoformat(), it["days"],
            money(it["value"])))
    if st["items"]:
        out.append("Stale value: %s %s" % (money(st["value"]), currency))
    out.append("")

    out.append("ABC CLASSES")
    out.append(LINE)
    for g in r["abc"]:
        skus = ", ".join(g["skus"][:6])
        if len(g["skus"]) > 6:
            skus += ", +%d more" % (len(g["skus"]) - 6)
        out.append("%s  %3d items %12s %6.1f%%  %s" % (g["class"], len(g["skus"]), money(g["value"]), g["share"], skus))
    out.append("")

    t = r["totals"]
    out.append("TOTALS")
    out.append(LINE)
    out.append("Items:        %d" % t["items"])
    out.append("Units:        %d" % t["units"])
    out.append("Stock value:  %s %s" % (money(t["stock_value"]), currency))
    out.append("Low stock:    %d" % t["low_stock"])
    out.append("Out of stock: %d" % t["out_of_stock"])
    if t["merged_rows"]:
        out.append("Merged duplicate rows: %d" % t["merged_rows"])
    if t["skipped_rows"]:
        out.append("Skipped rows: %d" % len(t["skipped_rows"]))
        for row in t["skipped_rows"]:
            out.append("  row %d: %s" % (row["row"], row["reason"]))
    return "\n".join(out) + "\n"
