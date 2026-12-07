import unittest
from datetime import date
from decimal import Decimal

from billing.periods import days_in_month, each_day, prorate


class DaysTest(unittest.TestCase):
    def test_days_in_month(self):
        self.assertEqual(days_in_month(date(2026, 4, 10)), 30)
        self.assertEqual(days_in_month(date(2028, 2, 1)), 29)

    def test_each_day_includes_both_ends(self):
        days = list(each_day(date(2026, 3, 30), date(2026, 4, 2)))
        self.assertEqual(
            days,
            [date(2026, 3, 30), date(2026, 3, 31), date(2026, 4, 1), date(2026, 4, 2)])

    def test_reversed_range_is_an_error(self):
        with self.assertRaises(ValueError):
            list(each_day(date(2026, 4, 2), date(2026, 4, 1)))


class ProrateTest(unittest.TestCase):
    def test_full_month_costs_full_price(self):
        price = prorate(Decimal("31.00"), date(2026, 1, 1), date(2026, 1, 31))
        self.assertEqual(price, Decimal("31.00"))

    def test_period_must_stay_in_one_month(self):
        with self.assertRaises(ValueError):
            prorate(Decimal("31.00"), date(2026, 1, 20), date(2026, 2, 5))


if __name__ == "__main__":
    unittest.main()
