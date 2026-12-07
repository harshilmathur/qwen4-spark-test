# billing

Small billing library used by the back office.

- `billing/money.py`: parse and format amounts (always `Decimal`).
- `billing/periods.py`: day ranges and pro-rata prices. A period includes its first and its last day.
- `billing/invoice.py`: invoices with lines, tax, notes and a plain-text summary.
  Amounts round to whole cents, half a cent rounds up.

Run the tests from this folder:

    python3 -m unittest
