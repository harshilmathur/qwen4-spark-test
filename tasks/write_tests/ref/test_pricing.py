"""Tests for pricing.py. Run with: python3 -m unittest"""

import unittest
from datetime import date

import pricing
from pricing import Coupon, CouponError, PricingError

TODAY = date(2026, 4, 2)


def percent(value=20, expires=date(2026, 4, 30), min_spend=0.0, max_discount=0.0):
    return Coupon("PCT", "percent", value, expires, min_spend, max_discount)


def fixed(value=10.0, expires=date(2026, 4, 30), min_spend=0.0):
    return Coupon("FIX", "fixed", value, expires, min_spend)


class VolumeDiscountTests(unittest.TestCase):
    def test_no_discount_below_first_tier(self):
        for quantity in (1, 2, 9):
            self.assertEqual(pricing.volume_discount_rate(quantity), 0.0)

    def test_tier_boundaries(self):
        cases = [(10, 0.05), (11, 0.05), (49, 0.05), (50, 0.10), (51, 0.10), (99, 0.10),
                 (100, 0.15), (101, 0.15), (5000, 0.15)]
        for quantity, rate in cases:
            with self.subTest(quantity=quantity):
                self.assertEqual(pricing.volume_discount_rate(quantity), rate)


class LineTotalTests(unittest.TestCase):
    def test_plain_line(self):
        self.assertEqual(pricing.line_total(19.99, 3), 59.97)

    def test_line_with_volume_discount(self):
        self.assertEqual(pricing.line_total(4.50, 12), 51.30)
        self.assertEqual(pricing.line_total(2.00, 50), 90.00)
        self.assertEqual(pricing.line_total(1.00, 100), 85.00)

    def test_result_is_rounded_to_cents(self):
        self.assertEqual(pricing.line_total(0.333, 10), 3.16)

    def test_free_item_is_allowed(self):
        self.assertEqual(pricing.line_total(0, 5), 0.0)

    def test_bad_input(self):
        for price, quantity in ((-0.01, 1), (5.0, 0), (5.0, -2), (5.0, 1.5), (5.0, "3")):
            with self.subTest(price=price, quantity=quantity):
                with self.assertRaises(PricingError):
                    pricing.line_total(price, quantity)


class CouponTests(unittest.TestCase):
    def test_percent(self):
        self.assertEqual(pricing.coupon_discount(80.0, percent(20), TODAY), 16.0)

    def test_percent_is_rounded(self):
        self.assertEqual(pricing.coupon_discount(111.27, percent(20), TODAY), 22.25)

    def test_percent_cap(self):
        self.assertEqual(pricing.coupon_discount(500.0, percent(20, max_discount=30), TODAY), 30.0)
        self.assertEqual(pricing.coupon_discount(100.0, percent(20, max_discount=30), TODAY), 20.0)

    def test_fixed(self):
        self.assertEqual(pricing.coupon_discount(80.0, fixed(10), TODAY), 10.0)

    def test_fixed_never_exceeds_amount(self):
        self.assertEqual(pricing.coupon_discount(6.5, fixed(10), TODAY), 6.5)

    def test_valid_on_the_expiry_day(self):
        coupon = percent(10, expires=TODAY)
        self.assertEqual(pricing.coupon_discount(50.0, coupon, TODAY), 5.0)

    def test_expired_the_day_after(self):
        coupon = percent(10, expires=date(2026, 4, 1))
        with self.assertRaises(CouponError):
            pricing.coupon_discount(50.0, coupon, TODAY)

    def test_expiry_uses_the_real_date_by_default(self):
        with self.assertRaises(CouponError):
            pricing.coupon_discount(50.0, percent(10, expires=date(2000, 1, 1)))
        self.assertEqual(pricing.coupon_discount(50.0, percent(10, expires=date(9999, 12, 31))), 5.0)

    def test_min_spend(self):
        coupon = fixed(5, min_spend=50)
        self.assertEqual(pricing.coupon_discount(50.0, coupon, TODAY), 5.0)
        with self.assertRaises(CouponError):
            pricing.coupon_discount(49.99, coupon, TODAY)

    def test_unknown_kind(self):
        with self.assertRaises(CouponError):
            pricing.coupon_discount(50.0, Coupon("X", "bogof", 1, date(2026, 4, 30)), TODAY)


class TaxTests(unittest.TestCase):
    def test_rates(self):
        self.assertEqual(pricing.tax_for(100.0, "CA"), 7.25)
        self.assertEqual(pricing.tax_for(100.0, "NY"), 8.88)
        self.assertEqual(pricing.tax_for(100.0, "TX"), 6.25)
        self.assertEqual(pricing.tax_for(100.0, "OR"), 0.0)

    def test_tax_is_rounded_to_cents(self):
        self.assertEqual(pricing.tax_for(19.99, "CA"), 1.45)
        self.assertEqual(pricing.tax_for(33.33, "TX"), 2.08)

    def test_region_is_case_insensitive(self):
        self.assertEqual(pricing.tax_for(100.0, " ca "), 7.25)

    def test_unknown_region(self):
        with self.assertRaises(PricingError):
            pricing.tax_for(100.0, "ZZ")


class ShippingTests(unittest.TestCase):
    def test_fee_below_threshold(self):
        self.assertEqual(pricing.shipping_for(74.99), 5.99)
        self.assertEqual(pricing.shipping_for(0.01), 5.99)

    def test_free_from_threshold(self):
        self.assertEqual(pricing.shipping_for(75.00), 0.0)
        self.assertEqual(pricing.shipping_for(300.0), 0.0)

    def test_empty_order_ships_free(self):
        self.assertEqual(pricing.shipping_for(0), 0.0)


class OrderTotalTests(unittest.TestCase):
    def test_readme_example(self):
        coupon = Coupon("SPRING20", "percent", 20, expires=date(2026, 4, 30), min_spend=50, max_discount=30)
        result = pricing.order_total([(19.99, 3), (4.50, 12)], "CA", coupon=coupon, today=TODAY)
        self.assertEqual(result, {"subtotal": 111.27, "discount": 22.25, "tax": 6.45,
                                  "shipping": 0.0, "total": 95.47})

    def test_small_order_pays_shipping_and_tax(self):
        result = pricing.order_total([(10.00, 2)], "TX")
        self.assertEqual(result, {"subtotal": 20.0, "discount": 0.0, "tax": 1.25,
                                  "shipping": 5.99, "total": 27.24})

    def test_coupon_can_push_order_below_free_shipping(self):
        result = pricing.order_total([(40.00, 2)], "OR", coupon=fixed(10), today=TODAY)
        self.assertEqual(result["discount"], 10.0)
        self.assertEqual(result["shipping"], 5.99)
        self.assertEqual(result["total"], 75.99)

    def test_tax_is_on_the_discounted_amount(self):
        result = pricing.order_total([(100.00, 1)], "CA", coupon=percent(60), today=TODAY)
        self.assertEqual(result["tax"], 2.90)
        self.assertEqual(result["shipping"], 5.99)
        self.assertEqual(result["total"], 48.89)

    def test_expired_coupon_rejects_the_order(self):
        with self.assertRaises(CouponError):
            pricing.order_total([(100.00, 1)], "CA", coupon=percent(50, expires=date(2026, 1, 1)), today=TODAY)

    def test_empty_order(self):
        self.assertEqual(pricing.order_total([], "NY"),
                         {"subtotal": 0.0, "discount": 0.0, "tax": 0.0, "shipping": 0.0, "total": 0.0})

    def test_bad_line_or_region(self):
        with self.assertRaises(PricingError):
            pricing.order_total([(5.0, 0)], "CA")
        with self.assertRaises(PricingError):
            pricing.order_total([(5.0, 1)], "Mars")


if __name__ == "__main__":
    unittest.main()
