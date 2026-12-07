# shop-pricing

`pricing.py` holds the price rules of the web shop: volume discount per order line, coupons,
sales tax and shipping. The checkout service imports `order_total`.

```python
from datetime import date
from pricing import Coupon, order_total

coupon = Coupon("SPRING20", "percent", 20, expires=date(2026, 4, 30), min_spend=50, max_discount=30)
order_total([(19.99, 3), (4.50, 12)], "CA", coupon=coupon, today=date(2026, 4, 2))
# {'subtotal': 111.27, 'discount': 22.25, 'tax': 6.45, 'shipping': 0.0, 'total': 95.47}
```

Run the tests with `python3 -m unittest`.
