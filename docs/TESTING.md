# V0.0.1 testing and quality review

**M4.7 passed for the local simulated V0.0.1 MVP.** All nine
[acceptance criteria](MVP.md#6-acceptance-criteria) below passed. This
record covers the working tree including uncommitted M4 files. It does
not certify a published package or a fresh checkout of the M3 commit.

## M4.7 isolated reproduction

The acceptance copy contained 42 tracked and intended untracked project
files, verified byte-for-byte before setup. It excluded Git metadata,
virtual environments, local databases, caches and build products. Only
the acceptance record and roadmap were finalised after the run.

The sandbox could not discover Python through the Windows launcher.
With permission, the documented PowerShell commands ran using the
registered Python 3.14.2 interpreter. A new virtual environment installed
all six pins from pip's wheel cache. A cold network download was untested.
SQLite was 3.50.4. All 185 tests passed in 1.73 seconds and pip check
reported no broken requirements.

| Step | Observed result |
| --- | --- |
| Initial import | 59 input, 59 cleaned, 12 products and 59 observations inserted, no duplicates or warnings |
| Reopen read-only | PH 19, TH 20, MY 20. All 59 simulated, one NULL sales count and 29 NULL rankings |
| Replay and reopen | Zero products or observations added, 59 stored matches skipped. Integrity and foreign key checks passed after both runs |
| Full ranking | All markets showed SIMULATED, four eligible, zero excluded. IDs 001, 004, 002, 003 matched the [worked results](TREND_METRICS.md#verified-simulated-positions) |
| Coverage | PH 002 showed 4/4/5, MY 003 showed 4/5/5, other rows showed 5/5/5. All zero baselines showed N/A percentage |
| MY top two | Explicit database path returned 001 and 004, showing 2 of 4 eligible |
| One-day PH window | Exit 0 with four insufficient histories, each explained |
| Missing file | Exit 1 with import guidance. No file created |
| Offset-free start | Exit 2 with an ISO timestamp example |

The isolated database SHA-256 matched the value recorded below after
initial ingestion, replay and CLI checks. The original demonstration file
was excluded from the copy and its checksum was unchanged.

## Reproduce the checks

After [Windows setup](../README.md#windows-development-setup), run from the
repository root in PowerShell. No demonstration database is required.

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m pip check
git diff --check
git diff --cached --check
```

Git's ordinary diff omits untracked files. During development, also use
`git diff --no-index --check -- /dev/null <file>` for each new file.

## Requirements-to-tests traceability

AC numbers follow the nine bullets in MVP section 6. FR numbers refer to
[Product Requirements](REQUIREMENTS.md). Paths below are relative to
[backend/tests](../backend/tests). Each row passed in the reviewed suite.

| Acceptance criterion | Requirement | Representative automated evidence | Verified outcome |
| --- | --- | --- | --- |
| AC1 Import data | FR-01 | test_adapters.py → test_full_sample_round_trip, test_sample_data.py → test_sample_history | All 59 records round-trip with the correct local offsets and currencies. |
| AC2 Handle invalid data | FR-01/02 | test_models.py → test_invalid_observation, test_adapters.py → test_bad_second_record, test_cleaning.py → test_conflict_stops_reading_and_reports_every_difference | Reject invalid fields with context, fail on conflicting payloads and preserve missing values. |
| AC3 Store standardised observations | FR-02/03 | test_database.py → test_schema_and_keys, test_ingestion.py → test_reopen_and_replay, test_repositories.py → test_sql_failure_rolls_back_batch | Composite keys, STRICT tables, atomic writes, 12 products and 59 observations after replay. |
| AC4 Retrieve history | FR-03 | test_queries.py → test_history_preserves_values_and_order, test_boundaries_and_provenance, test_sample_queries | Exact prices, offsets, NULLs, source separation, inclusive start and exclusive end. |
| AC5 Calculate growth | FR-04 | test_analytics.py → test_documented_examples, test_missing_endpoints_and_subsecond_precision, test_reset_and_recovery | Cumulative deltas, percentage and elapsed-day rates, including microseconds, gaps and resets. |
| AC6 Filter and rank | FR-04/05 | test_market_analysis.py → test_provenance_and_platform_isolation, test_ranking.py → test_simulated_market, test_cli.py → test_module_command | PH 19, TH 20 and MY 20 observations. Each market returns 001, 004, 002, 003 in order. |
| AC7 Core analytical tests | FR-04/05 | test_analytics.py → test_insufficient_histories, test_ranking.py → test_all_tie_breakers_and_decimal_precision, test_exclusions_preserve_diagnostics | Excluded histories retain evidence. Flat and zero-baseline products qualify. Ordering uses unrounded Decimal rates and all tie-breakers. |
| AC8 Identify simulation | FR-01/05, transparency | test_sample_data.py → test_json_and_simulation_labels, test_adapters.py → test_optional_metrics_and_provenance, test_cli.py → test_module_command | Explicit simulation flags, scoped source selection and visible SIMULATED output. |
| AC9 Run locally | MVP section 7 | test_cli.py → test_module_command, test_reset_replay_history_and_cli, test_limit_and_latest_name | Temporary file ingestion, reopening, history lookup, analysis, ranking, subprocess output and top-N limits. |

## Review findings and regression evidence

**Observation coverage.** The CLI previously supplied the five sample slots
for every database and time range. Two new regression checks reproduced
this before the fix. A custom PH window incorrectly printed 2/2/3 and
an extended window incorrectly retained five scheduled slots.

- Only the default demonstration location and windows fully inside
  [1 January, 6 January 2026) in market-local time use the documented
  [sample schedule](../data/sample/README.md). Only local noons inside
  the requested interval count. For PH 002 on 3–5 January the result is
  2/2/3. The missing day remains absent.
- Other database locations and windows extending beyond the sample dates
  report N/A for the expected count. The same custom PH example reads
  2/2/N/A. The first two numbers always count known sales and observed rows.
  See test_custom_database_has_no_assumed_schedule and
  test_sample_schedule_stays_inside_known_period.
- The three existing subprocess cases now check unknown coverage for
  custom files and retain the known coverage assertions using an isolated
  default path. PH 002 has 4/4/5 and MY 003 has 4/5/5.

**Pipeline interactions.** The reset replay test feeds two simulated
sources and one repeated input through the real adapter. Each run removes
one input duplicate. The first writes eight observations and replay skips
eight. A source-filtered read returns 48, 51, 0, 2. The full window excludes
one product. Starting at the reset yields two units/day with N/A percentage.
The existing late-conflict test checks that a prior stored row survives
and the new parent and observation roll back together.

**Assertion quality and isolation.** Model equality ignores names and
categories. The adapter round-trip checks all fields, and conflict tests
exercise name and category independently. Precision checks compare Decimal
representations and original offsets in addition to numeric equality.
Tests use fixed inputs, in-memory SQLite or pytest temporary directories.
The checked-in sample and fixtures are read-only inputs. CLI subprocesses
receive explicit temporary paths. The default-path test redirects the
module constant with pytest's scoped monkeypatch. No network or account
is required.

## Verification record and limitations

Windows, Python 3.14.2, pytest 9.2.0. The full suite passed **185 tests**
including 18 CLI cases. Pip reported no broken requirements. Git whitespace
checks passed. The local demonstration database's SHA-256 before and after
the suite was `48EC3E8C13D39B7D11EEE25F939A3DDD54ACA6F61B527E5F0AFBC471A012A4B9`.

- The default demonstration path assumes the documented sample. SQLite
  contains no independent schedule metadata. Replacing that file with
  unrelated data under the same provenance would invalidate the assumption.
- Test counts describe executed cases, not a line or branch coverage
  percentage. Python 3.12 and other operating systems remain unverified.
- FR-01 uses simulation and FR-05 covers individual market selection.
  Live data, cross-market aggregation, future demand prediction and
  FR-06 through FR-09 are outside the approved release.
- No unresolved blocking defect was found in the tested scope. The
  [trend limitations](TREND_METRICS.md#coverage-and-comparison-limits)
  still apply to partial histories and unobserved resets.
