# Data Model: FOMC Rate Decision Probabilities & Calibration

**Feature**: `001-fomc-rate-probabilities` | **Date**: 2026-12-21 | **Spec**: [spec.md](./spec.md)

## 1. Storage Architecture

### 1.1 Gzipped Raw-Data Archive (Immutable Source-of-Truth)

Raw responses fetched from public prediction markets and macroeconomic feeds are written once as
gzipped immutable files before normalization into SQLite:

```text
data/archive/
├── <source>/                     # e.g., kalshi, polymarket, treasury_yields, macro_cpi, macro_jobs
│   └── <YYYY>/<MM>/
│       └── <utc_iso>_<uuid8>.json.gz
└── archive_manifest.sqlite       # or tracked directly in raw_archive_batches table in main SQLite
```

Each archive entry is tracked in the `raw_archive_batches` SQLite table with:
- `batch_id` (TEXT PRIMARY KEY)
- `source` (TEXT NOT NULL)
- `fetched_at` (TEXT NOT NULL, UTC ISO-8601)
- `relative_path` (TEXT NOT NULL UNIQUE)
- `sha256` (TEXT NOT NULL)
- `record_count` (INTEGER NOT NULL)

This enables deterministic offline rebuilds and synthetic future-leak testing without live network
access.

### 1.2 SQLite WAL Database Configuration

- **Write connections**: `PRAGMA journal_mode = WAL; PRAGMA synchronous = NORMAL; PRAGMA foreign_keys = ON; PRAGMA busy_timeout = 5000;`
- **API read connections**: `PRAGMA query_only = ON; PRAGMA foreign_keys = ON; PRAGMA mmap_size = 268435456; PRAGMA busy_timeout = 2000;`

---

## 2. Relational Schema & Entities

### 2.1 `fomc_meetings` (`FOMCMeeting`)

Represents scheduled US Federal Reserve policy meetings (upcoming and historical).

| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `meeting_id` | TEXT | PRIMARY KEY | Canonical identifier, e.g. `fomc-2026-12-16` |
| `meeting_date` | TEXT | NOT NULL, UNIQUE | ISO date `YYYY-MM-DD` (decision day) |
| `decision_timestamp` | TEXT | NOT NULL | UTC ISO-8601 (`19:00:00Z` / `18:00:00Z` EDT) |
| `status` | TEXT | NOT NULL CHECK (`status IN ('upcoming', 'completed')`) | Lifecycle state |
| `is_scheduled` | INTEGER | NOT NULL DEFAULT 1 | `1` for scheduled FOMC meetings, `0` for unscheduled inter-meeting moves |
| `prior_lower_bps` | INTEGER | NOT NULL | Lower bound of target range before meeting (bps) |
| `prior_upper_bps` | INTEGER | NOT NULL | Upper bound of target range before meeting (bps) |
| `realized_lower_bps` | INTEGER | NULL | Lower bound after decision (`NULL` when `upcoming`) |
| `realized_upper_bps` | INTEGER | NULL | Upper bound after decision (`NULL` when `upcoming`) |
| `realized_outcome` | TEXT | CHECK (`realized_outcome IN ('cut', 'hold', 'raise') OR realized_outcome IS NULL`) | Realized outcome (`NULL` when `upcoming`) |

**Indexes**: `idx_fomc_meetings_status_date ON fomc_meetings(status, meeting_date)`.

**State Transitions**:
- `upcoming` (`realized_outcome IS NULL`) -> `completed` (`realized_outcome IN ('cut', 'hold', 'raise')`, `realized_lower_bps` & `realized_upper_bps` populated).

---

### 2.2 `market_snapshots` (`MarketSnapshot`)

Point-in-time public prediction-market implied probabilities mapped to `{cut, hold, raise}` for a
specific `FOMCMeeting`.

| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `snapshot_id` | TEXT | PRIMARY KEY | Deterministic UUID/hash of `(source, meeting_id, captured_at)` |
| `meeting_id` | TEXT | NOT NULL REFERENCES `fomc_meetings(meeting_id)` | Target meeting |
| `source` | TEXT | NOT NULL | Public market adapter ID (e.g. `kalshi`, `polymarket`) |
| `captured_at` | TEXT | NOT NULL | UTC ISO-8601 timestamp when market quote was observed |
| `p_cut` | REAL | NOT NULL CHECK (`p_cut >= 0.0 AND p_cut <= 1.0`) | Normalized implied cut probability |
| `p_hold` | REAL | NOT NULL CHECK (`p_hold >= 0.0 AND p_hold <= 1.0`) | Normalized implied hold probability |
| `p_raise` | REAL | NOT NULL CHECK (`p_raise >= 0.0 AND p_raise <= 1.0`) | Normalized implied raise probability |
| `raw_probability_sum` | REAL | NOT NULL | Sum of unnormalized bracket odds before normalization |
| `coverage_status` | TEXT | NOT NULL CHECK (`coverage_status IN ('complete', 'partial', 'stale', 'missing')`) | Data quality flag |
| `archive_batch_id` | TEXT | REFERENCES `raw_archive_batches(batch_id)` | Provenance link to `.json.gz` archive |

**Indexes**:
- `idx_market_snapshots_meeting_time ON market_snapshots(meeting_id, captured_at DESC)`
- `idx_market_snapshots_source_time ON market_snapshots(source, captured_at DESC)`

**Validation Rules**:
- `abs((p_cut + p_hold + p_raise) - 1.0) <= 1e-6`.
- At query cutoff `t_cut`, only rows with `captured_at <= t_cut` are visible.

---

### 2.3 `macro_observations` (`MacroObservation`)

Point-in-time public economic indicator observations (Treasury yields, inflation, employment).

| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `observation_id` | TEXT | PRIMARY KEY | Deterministic key `(series_id, reference_date, published_at)` |
| `series_id` | TEXT | NOT NULL | e.g. `UST_2Y`, `UST_10Y`, `EFFR`, `CPI_YOY`, `CORE_PCE_YOY`, `UNRATE` |
| `category` | TEXT | NOT NULL CHECK (`category IN ('treasury_yield', 'policy_rate', 'inflation', 'employment')`) | Indicator group |
| `reference_date` | TEXT | NOT NULL | Period/observation date (`YYYY-MM-DD`) |
| `published_at` | TEXT | NOT NULL | UTC ISO-8601 vintage timestamp when data became publicly available |
| `value` | REAL | NOT NULL | Numeric observation value (percent or level) |
| `source` | TEXT | NOT NULL | Public feed identifier |
| `archive_batch_id` | TEXT | REFERENCES `raw_archive_batches(batch_id)` | Provenance link |

**Indexes**:
- `idx_macro_obs_series_pub ON macro_observations(series_id, published_at DESC, reference_date DESC)`

**Validation Rules**:
- Walk-forward feature extraction at cutoff `t_cut` MUST filter strictly `published_at <= t_cut` and
  pick the latest `(reference_date, published_at)` vintage known at `t_cut`, preventing revision leakage.

---

### 2.4 `probability_estimates` (`ProbabilityEstimate`)

Statistical model probability estimates combining point-in-time market and macroeconomic signals.

| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `estimate_id` | TEXT | PRIMARY KEY | Unique deterministic estimate ID |
| `meeting_id` | TEXT | NOT NULL REFERENCES `fomc_meetings(meeting_id)` | Target meeting |
| `as_of` | TEXT | NOT NULL | Evaluation cutoff timestamp (UTC ISO-8601) |
| `horizon_label` | TEXT | NOT NULL | e.g. `current`, `T-24h`, `T-7d` |
| `p_cut` | REAL | NOT NULL | Combined model probability for `cut` |
| `p_hold` | REAL | NOT NULL | Combined model probability for `hold` |
| `p_raise` | REAL | NOT NULL | Combined model probability for `raise` |
| `ci_cut_low`, `ci_cut_high` | REAL | NOT NULL | 95% confidence interval bounds for `cut` |
| `ci_hold_low`, `ci_hold_high` | REAL | NOT NULL | 95% confidence interval bounds for `hold` |
| `ci_raise_low`, `ci_raise_high` | REAL | NOT NULL | 95% confidence interval bounds for `raise` |
| `macro_only_cut`, `macro_only_hold`, `macro_only_raise` | REAL | NOT NULL | Pure macro component probabilities |
| `market_snapshot_id` | TEXT | NULL REFERENCES `market_snapshots(snapshot_id)` | Market input if available (`NULL` if fallback to macro-only) |
| `model_version` | TEXT | NOT NULL | Estimator version + hyperparameter fingerprint |
| `feature_freshness_status` | TEXT | NOT NULL | `fresh`, `partial_stale`, or `market_missing` |
| `is_current` | INTEGER | NOT NULL DEFAULT 0 | `1` for latest active estimate per meeting |

**Indexes**:
- `idx_prob_est_current ON probability_estimates(is_current, meeting_id)`
- `idx_prob_est_meeting_asof ON probability_estimates(meeting_id, as_of DESC)`

**Validation Rules**:
- Each probability component satisfies `0.0 <= ci_low <= p <= ci_high <= 1.0`.
- `abs((p_cut + p_hold + p_raise) - 1.0) <= 1e-6`.

---

### 2.5 `calibration_runs`, `calibration_meeting_scores`, & `calibration_bins`

Walk-forward calibration comparison between statistical model and market across completed meetings.

**`calibration_runs` (`CalibrationRun`)**:
- `run_id` (TEXT PRIMARY KEY), `created_at` (TEXT), `horizon_label` (TEXT, e.g., `T-24h`), `seed` (INTEGER), `sample_size` (INTEGER), `small_sample_threshold` (INTEGER DEFAULT 30), `small_sample_notice` (TEXT NULL), `epsilon_clip` (REAL DEFAULT 1e-6)
- Model & Market aggregate scores with 95% bootstrap CIs:
  - `model_brier`, `model_brier_ci_low`, `model_brier_ci_high`
  - `market_brier`, `market_brier_ci_low`, `market_brier_ci_high`
  - `brier_diff` (`model - market`), `brier_diff_ci_low`, `brier_diff_ci_high`
  - `model_log_score`, `model_log_ci_low`, `model_log_ci_high`
  - `market_log_score`, `market_log_ci_low`, `market_log_ci_high`
  - `log_diff`, `log_diff_ci_low`, `log_diff_ci_high`
- `rebuild_duration_ms` (INTEGER), `is_latest` (INTEGER DEFAULT 0)

**`calibration_meeting_scores` (`CalibrationMeetingScore`)**:
- `run_id` (TEXT REFERENCES `calibration_runs(run_id)`), `meeting_id` (TEXT REFERENCES `fomc_meetings(meeting_id)`), `cutoff_timestamp` (TEXT), `realized_outcome` (TEXT), `model_p_cut`, `model_p_hold`, `model_p_raise`, `market_p_cut`, `market_p_hold`, `market_p_raise`, `model_brier`, `market_brier`, `model_log_score`, `market_log_score`. Primary key: `(run_id, meeting_id)`.

**`calibration_bins` (`CalibrationBin`)**:
- `run_id` (TEXT REFERENCES `calibration_runs(run_id)`), `forecaster` (`'model' | 'market'`), `bin_index` (INTEGER 0..4), `bin_label` (TEXT e.g. `'0.0-0.2'`), `count` (INTEGER), `mean_predicted` (REAL), `observed_frequency` (REAL), `ci_low` (REAL, Wilson 95%), `ci_high` (REAL, Wilson 95%). Primary key: `(run_id, forecaster, bin_index)`.

---

### 2.6 `alert_events` (`SharpMoveAlert`)

Audit log of rule-based sharp market probability moves and HMAC webhook delivery status.

| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `alert_id` | TEXT | PRIMARY KEY | Unique event UUID |
| `meeting_id` | TEXT | NOT NULL REFERENCES `fomc_meetings(meeting_id)` | Affected meeting |
| `outcome` | TEXT | NOT NULL CHECK (`outcome IN ('cut', 'hold', 'raise')`) | Outcome whose probability shifted |
| `prior_snapshot_id` | TEXT | NOT NULL REFERENCES `market_snapshots(snapshot_id)` | Baseline snapshot inside lookback window |
| `current_snapshot_id` | TEXT | NOT NULL REFERENCES `market_snapshots(snapshot_id)` | Triggering snapshot |
| `prior_probability` | REAL | NOT NULL | Probability at baseline |
| `current_probability` | REAL | NOT NULL | Probability at trigger |
| `delta` | REAL | NOT NULL | `current_probability - prior_probability` |
| `threshold_pp` | REAL | NOT NULL | Threshold rule applied (e.g. `0.10`) |
| `lookback_hours` | INTEGER | NOT NULL | Lookback window applied (e.g. `24`) |
| `detected_at` | TEXT | NOT NULL | UTC ISO-8601 timestamp |
| `delivery_status` | TEXT | NOT NULL CHECK (`delivery_status IN ('sent', 'failed', 'skipped_unconfigured')`) | Outbound delivery outcome |
| `http_status` | INTEGER | NULL | HTTP status code if delivery attempted |
| `delivery_attempts` | INTEGER | NOT NULL DEFAULT 0 | Number of attempts |

**Indexes**:
- `idx_alerts_detected_at ON alert_events(detected_at DESC)`
- `idx_alerts_dedupe ON alert_events(meeting_id, outcome, detected_at DESC)`

**Security Rule**: `alert_events` MUST NEVER store `FEDY_WEBHOOK_URL`, `FEDY_WEBHOOK_HMAC_SECRET`, or raw signature headers.
