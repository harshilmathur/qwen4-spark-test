import unittest
from decimal import Decimal

from billing.invoice import Invoice, LineItem


class LineItemTest(unittest.TestCase):
    def test_line_total(self):
        self.assertEqual(LineItem("Seat", "12.50", 4).total(), Decimal("50.00"))

    def test_quantity_must_be_positive(self):
        with self.assertRaises(ValueError):
            LineItem("Seat", "12.50", 0)


class InvoiceTest(unittest.TestCase):
    def test_subtotal(self):
        invoice = Invoice("Acme")
        invoice.add_line("Seat", "12.50", 4)
        invoice.add_line("Setup fee", "150")
        self.assertEqual(invoice.subtotal(), Decimal("200.00"))

    def test_total_with_tax(self):
        invoice = Invoice("Acme", tax_rate="0.19")
        invoice.add_line("Seat", "12.50", 4)
        invoice.add_line("Setup fee", "150")
        self.assertEqual(invoice.tax(), Decimal("38.00"))
        self.assertEqual(invoice.total(), Decimal("238.00"))

    def test_tax_rounds_half_a_cent_up(self):
        invoice = Invoice("Acme", tax_rate="0.0825")
        invoice.add_line("Support hour", "10.00")
        # 10.00 * 8.25% = 0.825 -> 0.83
        self.assertEqual(invoice.tax(), Decimal("0.83"))
        self.assertEqual(invoice.total(), Decimal("10.83"))

    def test_notes_are_per_invoice(self):
        first = Invoice("Acme")
        first.add_note("PO 4411")
        second = Invoice("Globex")
        self.assertEqual(second.notes, [])
        self.assertEqual(first.notes, ["PO 4411"])

    def test_summary(self):
        invoice = Invoice("Acme", tax_rate="0.19")
        invoice.add_line("Seat", "12.50", 4)
        text = invoice.summary()
        self.assertIn("Invoice for Acme", text)
        self.assertIn("4 x Seat: €50.00", text)
        self.assertIn("Total: €59.50", text)


if __name__ == "__main__":
    unittest.main()
