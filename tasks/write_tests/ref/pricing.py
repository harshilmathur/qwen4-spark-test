"""Order pricing for the web shop.

All money values are floats in the shop currency, rounded to 2 decimals at each step that the
customer can see (line total, coupon discount, tax, shipping, grand total).
"""

from dataclasses import dataclass
from datetime import date

# Volume discount: (minimum quantity of one product, discount rate). Highest tier first.
VOLUME_TIERS = [(100, 0.15), (50, 0.10), (10, 0.05)]

# Sales tax per region.
TAX_RATES = {"CA": 0.0725, "NY": 0.08875, "TX": 0.0625, "OR": 0.0}

SHIPPING_FEE = 5.99
FREE_SHIPPING_FROM = 75.00   # merchandise total after coupon, before tax


class PricingError(ValueError):
    """Bad input: negative price, zero quantity, unknown region."""


class CouponError(ValueError):
    """The coupon cannot be used for this order."""


@dataclass(frozen=True)
class Coupon:
    code: str
    kind: str                 # "percent" or "fixed"
    value: float              # percent points (20 = 20%) or a money amount
    expires: date             # last day on which the coupon is valid
    min_spend: float = 0.0    # merchandise total needed to use the coupon
    max_discount: float = 0.0  # cap for percent coupons, 0 = no cap


def volume_discount_rate(quantity):
    """Discount rate for `quantity` units of one product."""
    for minimum, rate in VOLUME_TIERS:
        if quantity >= minimum:
            return rate
    return 0.0


def line_total(unit_price, quantity):
    """Price of one order line after the volume discount."""
    if unit_price < 0:
        raise PricingError("unit price cannot be negative")
    if not isinstance(quantity, int) or quantity < 1:
        raise PricingError("quantity must be a whole number, 1 or more")
    gross = unit_price * quantity
    return round(gross * (1 - volume_discount_rate(quantity)), 2)


def coupon_discount(amount, coupon, today=None):
    """Money taken off `amount` by `coupon`. Raises CouponError if it cannot be used."""
    if today is None:
        today = date.today()
    if today > coupon.expires:
        raise CouponError("coupon %s has expired" % coupon.code)
    if amount < coupon.min_spend:
        raise CouponError("coupon %s needs a minimum spend of %.2f" % (coupon.code, coupon.min_spend))
    if coupon.kind == "percent":
        discount = amount * coupon.value / 100
        if coupon.max_discount > 0:
            discount = min(discount, coupon.max_discount)
    elif coupon.kind == "fixed":
        # a fixed coupon never makes the order negative, the rest of the coupon is lost
        discount = min(coupon.value, amount)
    else:
        raise CouponError("unknown coupon kind %r" % coupon.kind)
    return round(discount, 2)


def tax_for(amount, region):
    """Sales tax on `amount` for a region code such as "CA" (case does not matter)."""
    key = str(region).strip().upper()
    if key not in TAX_RATES:
        raise PricingError("unknown region %r" % region)
    return round(amount * TAX_RATES[key], 2)


def shipping_for(amount):
    """Shipping fee. Free from FREE_SHIPPING_FROM, and free for an empty order."""
    if amount == 0 or amount >= FREE_SHIPPING_FROM:
        return 0.0
    return SHIPPING_FEE


def order_total(lines, region, coupon=None, today=None):
    """Price a whole order.

    `lines` is a list of (unit_price, quantity). Returns a dict with the keys
    subtotal, discount, tax, shipping and total.

    Order of the steps: volume discount per line, then the coupon on the merchandise
    subtotal, then tax on the discounted merchandise (shipping is not taxed), then shipping.
    """
    subtotal = round(sum(line_total(price, qty) for price, qty in lines), 2)
    discount = 0.0
    if coupon is not None:
        discount = coupon_discount(subtotal, coupon, today)
    merchandise = round(subtotal - discount, 2)
    tax = tax_for(merchandise, region)
    shipping = shipping_for(merchandise)
    return {
        "subtotal": subtotal,
        "discount": discount,
        "tax": tax,
        "shipping": shipping,
        "total": round(merchandise + tax + shipping, 2),
    }
