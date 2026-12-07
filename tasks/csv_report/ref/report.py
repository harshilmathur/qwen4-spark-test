#!/usr/bin/env python3
"""Write report.md from sales.csv: total revenue, revenue per month, top 5 products.

Run in the folder that has sales.csv:  python3 report.py
"""
import csv
import sys
from collections import defaultdict
from decimal import Decimal, InvalidOperation

SOURCE = "sales.csv"
TARGET = "report.md"
TOP_N = 5


def read_sales(path):
    """Yield (month, product key, product label, amount) for each usable row."""
    with open(path, newline="", encoding="utf-8-sig") as handle:
        for number, row in enumerate(csv.DictReader(handle), start=2):
            values = {key: (value or "").strip() for key, value in row.items() if key}
            if not any(values.values()):
                continue  # empty row
            try:
                amount = Decimal(values["amount"])
            except (KeyError, InvalidOperation):
                print(f"skipped row {number}: bad amount", file=sys.stderr)
                continue
            label = " ".join(values.get("product", "").split())
            yield values.get("date", "")[:7], label.casefold(), label, amount


def money(amount):
    return f"{amount:,.2f}"


def main():
    total = Decimal("0")
    per_month = defaultdict(Decimal)
    per_product = defaultdict(Decimal)
    labels = {}
    rows = 0
    for month, key, label, amount in read_sales(SOURCE):
        rows += 1
        total += amount  # refunds are negative, so they reduce revenue
        per_month[month] += amount
        per_product[key] += amount
        labels.setdefault(key, label.title())

    top = sorted(per_product.items(), key=lambda item: (-item[1], item[0]))[:TOP_N]

    out = ["# Sales report", "", f"Source: `{SOURCE}`, {rows} rows.", "",
           f"**Total revenue: {money(total)}**", "",
           "## Revenue per month", "", "| Month | Revenue |", "|---|---:|"]
    for month in sorted(per_month):
        out.append(f"| {month} | {money(per_month[month])} |")
    out += ["", f"## Top {TOP_N} products by revenue", "", "| # | Product | Revenue |", "|---:|---|---:|"]
    for rank, (key, amount) in enumerate(top, start=1):
        out.append(f"| {rank} | {labels[key]} | {money(amount)} |")
    with open(TARGET, "w", encoding="utf-8") as handle:
        handle.write("\n".join(out) + "\n")
    print(f"wrote {TARGET}: total revenue {money(total)}")


if __name__ == "__main__":
    main()
