# Simulated product history

[simulated_products.json](simulated_products.json) is a fixed local test
dataset. Every name, price, rank and sales count is fictional. These records
exercise software behaviour and provide no evidence of market demand.
They contain no TikTok Shop observations and follow a project-specific JSON
format independent of any official API.

## Structure

The UTF-8 JSON array contains one object per observation. Product details
repeat so that each row can be checked independently against the
[V0.0.1 models](../../backend/commercepilot/models.py).

| Field | Meaning |
| --- | --- |
| `product` | Object containing `platform` (always `simulated`), `market`, `product_id`, `name` and `category`. Identify a listing by platform, market and ID together. Keep leading zeros in the ID. |
| `observed_at` | ISO 8601 timestamp with a UTC offset. Each scheduled observation is at local noon, 1–5 January 2026. |
| `price`, `currency` | Unit price as a decimal string for exact conversion to Python Decimal, plus local currency code. |
| `sales_count` | Cumulative units sold as of the timestamp. Zero is an observed count. JSON `null` means unavailable. |
| `ranking` | Fictional one-based source position or `null`. Ranks are independent of counts and need not form a continuous sequence in this sample. Neither metric represents a GMV range. |
| `data_source`, `is_simulated` | Source label `simulated_sample` and mandatory boolean `true`. Separate test fixtures use `simulated_fixture` and the same flag. |

## Coverage

| Market | Currency | UTC offset | Products | Observations |
| --- | --- | --- | ---: | ---: |
| Philippines (PH) | PHP | +08:00 | 4 | 19 |
| Thailand (TH) | THB | +07:00 | 4 | 20 |
| Malaysia (MY) | MYR | +08:00 | 4 | 20 |

All three markets reuse the following IDs for different fictional products.
Scenario labels describe the examples and do not define analytical thresholds.

| ID | Scenario | Example cumulative counts in PH, in date order |
| --- | --- | --- |
| 001 | Rapid growth | 10, 22, 49, 91, 156 |
| 002 | Slow growth | 41, 42, absent, 43, 44 |
| 003 | No growth | 19, 19, 19, 19, 19 |
| 004 | Zero initial sales | 0, 0, 2, 4, 7 |

On 3 January, PH 002 has no row. MY 003 has a row with a price and rank
but a `null` sales count. Neither case supplies a zero. Across 59 rows,
one sales count and 29 rankings are unavailable.

## Separate test fixtures

- [Invalid records](../../backend/tests/fixtures/invalid_records.json)
  contain one error each, in order: negative price, negative sales count,
  zero rank and a timestamp missing its UTC offset.
- [Counter reset](../../backend/tests/fixtures/counter_reset.json) follows
  one product through 48, 51, 0 and 2 units. Each snapshot is valid alone.
  The drop to zero is an intentional reset across observations.

Run the full suite from the repository root in PowerShell with
`.\.venv\Scripts\python.exe -m pytest`.
