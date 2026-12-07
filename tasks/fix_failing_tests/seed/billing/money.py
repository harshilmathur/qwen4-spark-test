"""Money helpers. Amounts are always Decimal, never float."""
from decimal import Decimal, InvalidOperation

CENT = Decimal("0.01")

SYMBOLS = {"EUR": "€", "USD": "$", "GBP": "£"}


def parse_amount(text):
    """Turn user input such as "1,234.50" or " 12 " into a Decimal.

    Raises ValueError for text that is not a number.
    """
    if isinstance(text, Decimal):
        return text
    cleaned = str(text).strip().replace(",", "")
    for symbol in SYMBOLS.values():
        cleaned = cleaned.replace(symbol, "")
    try:
        return Decimal(cleaned)
    except InvalidOperation:
        raise ValueError(f"not an amount: {text!r}") from None


def format_amount(amount, currency="EUR"):
    """Format a Decimal for display: 1234.5 -> "€1,234.50"."""
    symbol = SYMBOLS.get(currency, currency + " ")
    sign = "-" if amount < 0 else ""
    return f"{sign}{symbol}{abs(amount):,.2f}"
