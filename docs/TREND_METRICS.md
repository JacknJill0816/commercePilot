# M4.1 — Historical sales trends for V0.0.1

**Approved methodology.** Rank products by the average number of additional
units recorded per elapsed day. Show the absolute change, percentage change
and observation coverage alongside the rate. These measures describe past
counter movement. They cannot predict future demand or establish whether
sales are accelerating. All examples below are simulated.

## Measurement and scope

Use the [MVP](MVP.md) definition of `sales_count` as cumulative units sold
at the observation instant. Use only counters with consistent definitions
over time. Orders, period totals, price, GMV ranges and the source's
`ranking` field cannot substitute for a cumulative count. See the
[source limitations](DATA_SOURCES.md#metric-interpretation).

1. Require explicit timezone-aware `start` and `end` with start before end.
   Follow the [repository](DATABASE_SCHEMA.md#retrieval-and-indexes) interval
   **[start, end)**. Compare UTC instants, including the start and excluding
   the end. For a local calendar window, supply both local boundaries with
   their applicable offsets. Never borrow a baseline from outside the window.
2. Partition by **(platform, market, product_id, data_source, is_simulated)**.
   Changes of name or category do not split a listing. Preserve its full key
   on every result. Keep observations from different sources separate even
   if the clocks and counts agree.
3. Use validated, deduplicated observations in ascending UTC order.
   Follow the [cleaning policy](ARCHITECTURE.md#32-data-processing) for
   conflicts. Abort on conflicting observation identities before analysis.
   A valid sales point has an observed nonnegative integer count, including
   zero. A missing source rank has no effect on sales eligibility.
4. Within each partition, compare **every consecutive pair of known counts**
   in the window, including across gaps and ingestion batches. Any decrease
   flags a possible reset or correction. Record the two timestamps and counts,
   retain the history, suppress all three metrics and exclude it from ranking.
   Even a later recovery above the starting count cannot clear this flag.
   Do not splice segments, clamp negative changes or infer lost sales.
5. Require at least two valid points at distinct instants. Otherwise report
   insufficient observations, leave all metrics unavailable and omit the
   history from ranking. An empty query yields no trend rows.

## Formulas

Let **S₀** and **S₁** be the earliest and latest valid cumulative counts
in the window, at **t₀** and **t₁**. Let **D** be the exact elapsed UTC
seconds from t₀ to t₁ divided by 86,400. Require D > 0. Retain fractional
days, including sub-day spans. Neither the requested window length nor
the number of rows determines D.

| Metric | Formula | Interpretation |
| --- | --- | --- |
| Absolute sales growth | Δ = S₁ − S₀ | Additional units recorded between the two snapshots |
| Percentage sales growth | 100 × Δ / S₀ when S₀ > 0 | Percentage increase relative to the initial cumulative total |
| Average daily sales growth | Δ / D | Mean additional units per 24 hours over the measured span |

For S₀ = 0, percentage growth is unavailable even when S₁ = 0. Absolute and
daily growth remain valid. A positive, unchanged baseline gives zero for
all three metrics. Mark growth as positive only when Δ > 0. Percentage
growth depends heavily on the starting total and can favour small baselines.

Represent unavailable values as `None` and display them as **N/A** with
a reason. Round rates and percentages to two decimals for display only.
Compute rates from integer unit differences and exact elapsed microseconds.
Compare the resulting Decimal values directly, before display rounding.

## Coverage and comparison limits

Report the requested window, first and last valid timestamps, elapsed days,
observed row count, valid count and number of rows with missing sales.
When the schedule is known, also show expected slots, absent slots and
valid slots / expected slots. Count a scheduled slot once. Without a known
schedule, leave expected coverage unknown. A valid-row fraction alone
cannot reveal missing rows.

Keep NULL counts and absent snapshots distinct. Never fill either with
zero, carry values forward or interpolate. Missing endpoints shorten the
measured span. Interior gaps leave the endpoint difference measurable but
hide when sales occurred and can conceal resets. A late source update can
truncate the latest span. Show the last measured time rather than assuming
the requested end was observed.

## M4.2 single-history interface

[`calculate_trend`](../backend/commercepilot/analytics.py) accepts an iterable
of ProductObservation objects and two required aware datetime bounds.
For example, given a single history and a known schedule of reporting instants:

```python
from commercepilot.analytics import calculate_trend

result = calculate_trend(history, start, end, expected_timestamps=slots)
```

The caller supplies one history. Mixed identities, sources or simulation
flags anywhere in the input raise ValueError. The cleaner handles duplicate
and conflicting observations inside the window. No database access occurs.
TrendResult exposes the identity, source, simulation flag, UTC bounds,
first and last valid UTC instants, elapsed days, observed and valid counts,
missing sales count and any decrease pairs. Empty input returns insufficient
status with unknown identity and provenance. Omit empty inputs from lists.

| Status | Available metrics |
| --- | --- |
| `ok` | All three |
| `zero_baseline` | Absolute and average daily growth only |
| `insufficient_observations` | None |
| `counter_decrease` | None. Inspect `decreases` for the affected snapshots. |

`absolute_growth` is an exact integer. `percentage_growth` and
`average_daily_growth` use Decimal division at the active context precision.
The daily rate uses integer microseconds directly to avoid first rounding
elapsed days. One valid point spans zero days. No valid point has no span.

Omit `expected_timestamps` to leave `result.schedule` unknown. Otherwise,
provide explicit aware instants. Only distinct UTC slots within the window
count. Matching is exact. Off-schedule measurements still inform growth.
An absent slot has no row, whereas an observed slot with a NULL count
is present but invalid for sales. The schedule fraction is unavailable
when the window contains no expected slots.

## M4.3 market analysis

[`analyse_market`](../backend/commercepilot/market_analysis.py) takes an
existing ProductRepository. The caller owns its connection. Supply every
selector explicitly, including a boolean simulation flag and two aware
window bounds. For example, with an initialised repository holding the sample:

```python
from datetime import datetime, timedelta
from commercepilot.market_analysis import analyse_market

start = datetime.fromisoformat("2026-01-01T00:00:00+08:00")
result = analyse_market(
    repository,
    market="PH",
    platform="simulated",
    data_source="simulated_sample",
    is_simulated=True,
    start=start,
    end=start + timedelta(days=5),
    expected_timestamps=(start + timedelta(days=i, hours=12) for i in range(5)),
)
```

The service validates the selection, calls `get_market_observations` once,
and rejects any row outside that scope. It groups by the full five-part
history key and delegates each group to `calculate_trend`. The optional
schedule is materialised once for reuse. Supply the correct local reporting
instants for each market. Omitting it leaves expected coverage unknown.

MarketAnalysisResult retains the selection and UTC window. Its `trends`
tuple is sorted by identity, independent of sales performance. A selection
without matches returns an empty tuple. Products with no observed rows in
the window get no synthetic history. A product with even one matching row
retains its individual status, metrics, coverage and decrease details.
The service holds one market window in memory and does no aggregation,
ranking or prediction. Analytics remains independent of SQLite.

## M4.4 ranking policy

Produce a separate list per platform, market, source, simulation status
and requested window. Each eligible product occupies one position. Include
flat histories and zero baselines. Flag incomplete coverage and short spans
beside the rank. The proposed MVP has no additional coverage cutoff.
Daily rates allow comparison across unequal spans, but a brief burst can
outrank sustained sales. Different effective dates may capture different
promotions or reporting delays.

Sort by the following keys in order and assign consecutive ranks from 1.

1. Average daily sales growth, descending.
2. Absolute sales growth, descending. At equal positive rates this favours
   the longer observed span.
3. Number of valid sales observations, descending.
4. Product ID, ascending as case-sensitive text, preserving leading zeros.
   All other identity components are fixed within the list.

This derived position is separate from the source's reported ranking.
Show excluded histories and reasons separately so omissions are visible.

### Ranking interface

Pass the market result from the previous example directly to
[`rank_products`](../backend/commercepilot/ranking.py). Ranking uses only
the supplied analysis and can run after the database connection closes.

```python
from commercepilot.ranking import rank_products

ranking = rank_products(result)
positions = [(p.position, p.trend.product_identity) for p in ranking.ranked_products]
exclusions = [(t.product_identity, t.status) for t in ranking.excluded]
```

MarketRankingResult retains the original MarketAnalysisResult in `analysis`.
Each RankedProduct pairs a one-based `position` with its original `trend`,
including coverage, provenance and unavailable measurements. The position
never reads or changes ProductObservation.ranking. For example, PH 001's
first synthetic source rank is 12 and its calculated position is 1.

Histories with insufficient observations or counter decreases go into
`excluded` in product identity order, with their status and decrease details.
They consume no positions. An empty analysis returns two empty tuples and
preserves its scope. The function raises ValueError for duplicate identities
or scope mismatches, including among excluded histories. It compares window
bounds as UTC instants. It uses the Decimal precision supplied by M4.2
without further rounding. Rates already equal at that precision proceed
to the next tie-breaker.

### Verified simulated positions

For the five local dates below, all four products in each market qualified.
The entries show product ID and units per elapsed day.

| Position | PH | TH | MY |
| ---: | --- | --- | --- |
| 1 | 001 (36.50) | 001 (31.75) | 001 (39.00) |
| 2 | 004 (1.75) | 004 (1.25) | 004 (1.50) |
| 3 | 002 (0.75) | 002 (1.00) | 002 (0.75) |
| 4 | 003 (0.00) | 003 (0.00) | 003 (0.00) |

## Worked examples using simulated data

Use the [sample](../data/sample/simulated_products.json) with platform
`simulated`, source `simulated_sample` and `is_simulated = true`.
For each market select 1 January 2026 at local midnight through 6 January
at local midnight, end exclusive. PH and MY use +08:00, TH uses +07:00.
The [sample schedule](../data/sample/README.md) has five local noon slots.
Noon on 1 January to noon on 5 January spans **96 hours = 4 days**.

### Philippines ranking

| Rank | ID and fictional product | Valid slots | S₀ → S₁ | Δ units | Growth | Units/day |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 001 Lumafern Pebble Lamp | 5/5 | 10 → 156 | 146 | 1,460.00% | 36.50 |
| 2 | 004 Lumafern Pebble Cup | 5/5 | 0 → 7 | 7 | N/A | 1.75 |
| 3 | 002 Lumafern Pebble Pouch | 4/5 | 41 → 44 | 3 | 7.32% | 0.75 |
| 4 | 003 Lumafern Pebble Clip | 5/5 | 19 → 19 | 0 | 0.00% | 0.00 |

For PH 002 the 3 January row is absent. Four observed rows span four
days. The rate is (44 − 41) / 4 = 0.75 units/day. Dividing by three
row-to-row intervals would overstate it. For PH 004 the zero starting
count makes only the percentage unavailable.

### Other markets and shorter windows

- **TH 001** has counts 5, 15, 36, 74 and 132. The increase is 127 units,
  or 2,540.00%, averaging 31.75 units/day. Its shared ID with PH 001
  does not link the histories or their rankings.
- **MY 003** has five rows but only four valid counts. The 3 January
  count is NULL. The known endpoints are both 27, giving zero growth
  over four days. In the local window [3 January, 5 January) only
  4 January has a valid count. All metrics are unavailable for that window.
- **PH 002** in [3 January, 6 January) has two valid noons, 4 and 5 January.
  The effective span is one day. Counts 43 → 44 give 1 unit, 2.33% and
  1.00 unit/day. Flag coverage of 2/3 even though both stored rows are valid.
- **PH 004** in [1 January, 3 January) has 0 → 0 over one day.
  Absolute and daily growth are zero. Percentage growth remains unavailable.

### Counter reset

The separate [simulated reset fixture](../backend/tests/fixtures/counter_reset.json)
uses source `simulated_fixture`. Its PH history reads 48 → 51 → 0 → 2.
The fall from 51 on 2 January to 0 on 3 January excludes the entire
selected history. Reporting a loss of 46 units would misinterpret a
discontinuous counter. A later window containing only 0 → 2 can qualify
on its own. The proposed rule checks only decreases visible in the window.

## V0.0.1 scope

- Incomplete histories remain eligible with visible coverage. No minimum
  span applies beyond two distinct valid instants.
- Reset detection uses only the selected window. A drop across the left
  boundary may go undetected.

The examples validate the proposed calculations against fictional inputs.
They provide no evidence of actual market demand or future sales.
