import unittest
from decimal import Decimal

from billing.money import format_amount, parse_amount


class ParseAmountTest(unittest.TestCase):
    def test_plain_number(self):
        self.assertEqual(parse_amount("12.50"), Decimal("12.50"))

    def test_thousands_separator_and_spaces(self):
        self.assertEqual(parse_amount(" 1,234.50 "), Decimal("1234.50"))

    def test_currency_symbol(self):
        self.assertEqual(parse_amount("€99"), Decimal("99"))

    def test_rejects_text(self):
        with self.assertRaises(ValueError):
            parse_amount("twelve")


class FormatAmountTest(unittest.TestCase):
    def test_format(self):
        self.assertEqual(format_amount(Decimal("1234.5")), "€1,234.50")

    def test_negative(self):
        self.assertEqual(format_amount(Decimal("-3"), "USD"), "-$3.00")


if __name__ == "__main__":
    unittest.main()
