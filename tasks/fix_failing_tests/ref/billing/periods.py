"""Billing periods: day ranges and pro-rata prices for part of a month."""
import calendar
from datetime import timedelta


def days_in_month(day):
    """Number of days in the month that contains `day`."""
    return calendar.monthrange(day.year, day.month)[1]


def each_day(start, end):
    """Yield every date from `start` to `end`. Both ends are included."""
    if end < start:
        raise ValueError("end is before start")
    for offset in range((end - start).days + 1):
        yield start + timedelta(days=offset)


def count_days(start, end):
    """Number of billable days from `start` to `end`, both included."""
    return sum(1 for _ in each_day(start, end))


def prorate(monthly_price, start, end):
    """Price of a monthly plan that is used from `start` to `end` (inclusive).

    Both dates must be in the same month. A full month costs the full price.
    The result is not rounded; the invoice rounds it.
    """
    if (start.year, start.month) != (end.year, end.month):
        raise ValueError("a prorated period must stay inside one month")
    return monthly_price * count_days(start, end) / days_in_month(start)
