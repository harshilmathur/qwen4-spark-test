"""Invoices: lines, tax and totals."""
from decimal import ROUND_HALF_UP, Decimal

from billing.money import CENT, format_amount, parse_amount
from billing.periods import prorate


def _cents(value):
    """Round to whole cents. Half a cent rounds up: 0.125 -> 0.13."""
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


class LineItem:
    def __init__(self, description, unit_price, quantity=1):
        if quantity <= 0:
            raise ValueError("quantity must be positive")
        self.description = description
        self.unit_price = parse_amount(unit_price)
        self.quantity = quantity

    def total(self):
        return self.unit_price * self.quantity


class Invoice:
    def __init__(self, customer, tax_rate="0", notes=None):
        self.customer = customer
        self.tax_rate = Decimal(str(tax_rate))
        self.lines = []
        self.notes = list(notes) if notes is not None else []

    def add_line(self, description, unit_price, quantity=1):
        line = LineItem(description, unit_price, quantity)
        self.lines.append(line)
        return line

    def add_prorated_line(self, description, monthly_price, start, end):
        """Add one line for a monthly plan that was used from start to end."""
        price = _cents(prorate(parse_amount(monthly_price), start, end))
        return self.add_line(f"{description} ({start:%d %b} - {end:%d %b})", price)

    def add_note(self, text):
        self.notes.append(text)

    def subtotal(self):
        return sum((line.total() for line in self.lines), Decimal("0"))

    def tax(self):
        return _cents(self.subtotal() * self.tax_rate)

    def total(self):
        return _cents(self.subtotal()) + self.tax()

    def summary(self, currency="EUR"):
        """Plain-text invoice, one line per item, then tax, total and notes."""
        rows = [f"Invoice for {self.customer}"]
        for line in self.lines:
            rows.append(
                f"  {line.quantity} x {line.description}: {format_amount(line.total(), currency)}")
        rows.append(f"  Tax: {format_amount(self.tax(), currency)}")
        rows.append(f"  Total: {format_amount(self.total(), currency)}")
        for note in self.notes:
            rows.append(f"  Note: {note}")
        return "\n".join(rows)
