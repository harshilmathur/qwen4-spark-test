# Shop sales export

`sales.csv` is the raw export from the shop back office, January to June 2026, one row per order line.

Columns: `date` (YYYY-MM-DD), `order_id`, `product`, `quantity`, `amount` (line total in EUR).

The export is not clean. People type product names by hand in the back office, and the tool
puts empty rows between batches.
