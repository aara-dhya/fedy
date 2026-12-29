import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

_WRITE_PRAGMAS = (
    "PRAGMA journal_mode=WAL;",
    "PRAGMA synchronous=NORMAL;",
    "PRAGMA foreign_keys=ON;",
    "PRAGMA busy_timeout=5000;",
)

_READ_PRAGMAS = (
    "PRAGMA query_only=ON;",
    "PRAGMA foreign_keys=ON;",
    "PRAGMA mmap_size=268435456;",
    "PRAGMA busy_timeout=2000;",
)

@contextmanager
def connect_write(db_path: Path | str) -> Iterator[sqlite3.Connection]:
    """Open a read-write SQLite WAL connection and commit/rollback + close on exit."""
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    try:
        conn.row_factory = sqlite3.Row
        for pragma in _WRITE_PRAGMAS:
            conn.execute(pragma)
        yield conn
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()


@contextmanager
def connect_read(db_path: Path | str) -> Iterator[sqlite3.Connection]:
    """Open a strictly read-only SQLite connection and close it on exit."""
    resolved = Path(db_path).resolve()
    if not resolved.exists():
        raise FileNotFoundError(f"SQLite database not found: {resolved}")
    conn = sqlite3.connect(f"{resolved.as_uri()}?mode=ro", uri=True)
    try:
        conn.row_factory = sqlite3.Row
        for pragma in _READ_PRAGMAS:
            conn.execute(pragma)
        yield conn
    finally:
        conn.close()

SCHEMA_SQL: str = """
CREATE TABLE IF NOT EXISTS raw_archive_batches (
    batch_id TEXT PRIMARY KEY,
    source TEXT NOT NULL,
    fetched_at TEXT NOT NULL,
    relative_path TEXT NOT NULL UNIQUE,
    sha256 TEXT NOT NULL,
    record_count INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS fomc_meetings (
    meeting_id TEXT PRIMARY KEY,
    meeting_date TEXT NOT NULL UNIQUE,
    decision_timestamp TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('upcoming', 'completed')),
    is_scheduled INTEGER NOT NULL DEFAULT 1,
    prior_lower_bps INTEGER NOT NULL,
    prior_upper_bps INTEGER NOT NULL,
    realized_lower_bps INTEGER,
    realized_upper_bps INTEGER,
    realized_outcome TEXT CHECK (
        realized_outcome IN ('cut', 'hold', 'raise') OR realized_outcome IS NULL
    )
);

CREATE INDEX IF NOT EXISTS idx_fomc_meetings_status_date
    ON fomc_meetings(status, meeting_date);

CREATE TABLE IF NOT EXISTS market_snapshots (
    snapshot_id TEXT PRIMARY KEY,
    meeting_id TEXT NOT NULL REFERENCES fomc_meetings(meeting_id),
    source TEXT NOT NULL,
    captured_at TEXT NOT NULL,
    p_cut REAL NOT NULL CHECK (p_cut >= 0.0 AND p_cut <= 1.0),
    p_hold REAL NOT NULL CHECK (p_hold >= 0.0 AND p_hold <= 1.0),
    p_raise REAL NOT NULL CHECK (p_raise >= 0.0 AND p_raise <= 1.0),
    raw_probability_sum REAL NOT NULL,
    coverage_status TEXT NOT NULL CHECK (
        coverage_status IN ('complete', 'partial', 'stale', 'missing')
    ),
    archive_batch_id TEXT REFERENCES raw_archive_batches(batch_id),
    CHECK (abs((p_cut + p_hold + p_raise) - 1.0) <= 1e-6)
);

CREATE INDEX IF NOT EXISTS idx_market_snapshots_meeting_time
    ON market_snapshots(meeting_id, captured_at DESC);

CREATE INDEX IF NOT EXISTS idx_market_snapshots_source_time
    ON market_snapshots(source, captured_at DESC);

CREATE TABLE IF NOT EXISTS macro_observations (
    observation_id TEXT PRIMARY KEY,
    series_id TEXT NOT NULL,
    category TEXT NOT NULL CHECK (
        category IN ('treasury_yield', 'policy_rate', 'inflation', 'employment')
    ),
    reference_date TEXT NOT NULL,
    published_at TEXT NOT NULL,
    value REAL NOT NULL,
    source TEXT NOT NULL,
    archive_batch_id TEXT REFERENCES raw_archive_batches(batch_id)
);

CREATE INDEX IF NOT EXISTS idx_macro_obs_series_pub
    ON macro_observations(series_id, published_at DESC, reference_date DESC);

CREATE TABLE IF NOT EXISTS probability_estimates (
    estimate_id TEXT PRIMARY KEY,
    meeting_id TEXT NOT NULL REFERENCES fomc_meetings(meeting_id),
    as_of TEXT NOT NULL,
    horizon_label TEXT NOT NULL,
    p_cut REAL NOT NULL CHECK (p_cut >= 0.0 AND p_cut <= 1.0),
    p_hold REAL NOT NULL CHECK (p_hold >= 0.0 AND p_hold <= 1.0),
    p_raise REAL NOT NULL CHECK (p_raise >= 0.0 AND p_raise <= 1.0),
    ci_cut_low REAL NOT NULL,
    ci_cut_high REAL NOT NULL,
    ci_hold_low REAL NOT NULL,
    ci_hold_high REAL NOT NULL,
    ci_raise_low REAL NOT NULL,
    ci_raise_high REAL NOT NULL,
    macro_only_cut REAL NOT NULL,
    macro_only_hold REAL NOT NULL,
    macro_only_raise REAL NOT NULL,
    market_snapshot_id TEXT REFERENCES market_snapshots(snapshot_id),
    model_version TEXT NOT NULL,
    feature_freshness_status TEXT NOT NULL CHECK (
        feature_freshness_status IN ('fresh', 'partial_stale', 'market_missing')
    ),
    is_current INTEGER NOT NULL DEFAULT 0,
    CHECK (abs((p_cut + p_hold + p_raise) - 1.0) <= 1e-6),
    CHECK (
        0.0 <= ci_cut_low AND ci_cut_low <= p_cut
        AND p_cut <= ci_cut_high AND ci_cut_high <= 1.0
    ),
    CHECK (
        0.0 <= ci_hold_low AND ci_hold_low <= p_hold
        AND p_hold <= ci_hold_high AND ci_hold_high <= 1.0
    ),
    CHECK (
        0.0 <= ci_raise_low AND ci_raise_low <= p_raise
        AND p_raise <= ci_raise_high AND ci_raise_high <= 1.0
    )
);

CREATE INDEX IF NOT EXISTS idx_prob_est_current
    ON probability_estimates(is_current, meeting_id);

CREATE INDEX IF NOT EXISTS idx_prob_est_meeting_asof
    ON probability_estimates(meeting_id, as_of DESC);

CREATE TABLE IF NOT EXISTS calibration_runs (
    run_id TEXT PRIMARY KEY,
    created_at TEXT NOT NULL,
    horizon_label TEXT NOT NULL,
    seed INTEGER NOT NULL,
    sample_size INTEGER NOT NULL,
    small_sample_threshold INTEGER NOT NULL DEFAULT 30,
    small_sample_notice TEXT,
    epsilon_clip REAL NOT NULL DEFAULT 1e-6,
    model_brier REAL NOT NULL,
    model_brier_ci_low REAL NOT NULL,
    model_brier_ci_high REAL NOT NULL,
    market_brier REAL NOT NULL,
    market_brier_ci_low REAL NOT NULL,
    market_brier_ci_high REAL NOT NULL,
    brier_diff REAL NOT NULL,
    brier_diff_ci_low REAL NOT NULL,
    brier_diff_ci_high REAL NOT NULL,
    model_log_score REAL NOT NULL,
    model_log_ci_low REAL NOT NULL,
    model_log_ci_high REAL NOT NULL,
    market_log_score REAL NOT NULL,
    market_log_ci_low REAL NOT NULL,
    market_log_ci_high REAL NOT NULL,
    log_diff REAL NOT NULL,
    log_diff_ci_low REAL NOT NULL,
    log_diff_ci_high REAL NOT NULL,
    rebuild_duration_ms INTEGER NOT NULL,
    is_latest INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_calibration_runs_horizon_latest
    ON calibration_runs(horizon_label, is_latest);

CREATE TABLE IF NOT EXISTS calibration_meeting_scores (
    run_id TEXT NOT NULL REFERENCES calibration_runs(run_id),
    meeting_id TEXT NOT NULL REFERENCES fomc_meetings(meeting_id),
    cutoff_timestamp TEXT NOT NULL,
    realized_outcome TEXT NOT NULL CHECK (realized_outcome IN ('cut', 'hold', 'raise')),
    model_p_cut REAL NOT NULL,
    model_p_hold REAL NOT NULL,
    model_p_raise REAL NOT NULL,
    market_p_cut REAL NOT NULL,
    market_p_hold REAL NOT NULL,
    market_p_raise REAL NOT NULL,
    model_brier REAL NOT NULL,
    market_brier REAL NOT NULL,
    model_log_score REAL NOT NULL,
    market_log_score REAL NOT NULL,
    PRIMARY KEY (run_id, meeting_id)
);

CREATE TABLE IF NOT EXISTS calibration_bins (
    run_id TEXT NOT NULL REFERENCES calibration_runs(run_id),
    forecaster TEXT NOT NULL CHECK (forecaster IN ('model', 'market')),
    bin_index INTEGER NOT NULL CHECK (bin_index BETWEEN 0 AND 4),
    bin_label TEXT NOT NULL,
    count INTEGER NOT NULL,
    mean_predicted REAL NOT NULL,
    observed_frequency REAL NOT NULL,
    ci_low REAL NOT NULL,
    ci_high REAL NOT NULL,
    PRIMARY KEY (run_id, forecaster, bin_index)
);

CREATE TABLE IF NOT EXISTS alert_events (
    alert_id TEXT PRIMARY KEY,
    meeting_id TEXT NOT NULL REFERENCES fomc_meetings(meeting_id),
    outcome TEXT NOT NULL CHECK (outcome IN ('cut', 'hold', 'raise')),
    prior_snapshot_id TEXT NOT NULL REFERENCES market_snapshots(snapshot_id),
    current_snapshot_id TEXT NOT NULL REFERENCES market_snapshots(snapshot_id),
    prior_probability REAL NOT NULL,
    current_probability REAL NOT NULL,
    delta REAL NOT NULL,
    threshold_pp REAL NOT NULL,
    lookback_hours INTEGER NOT NULL,
    detected_at TEXT NOT NULL,
    delivery_status TEXT NOT NULL CHECK (
        delivery_status IN ('sent', 'failed', 'skipped_unconfigured')
    ),
    http_status INTEGER,
    delivery_attempts INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_alerts_detected_at
    ON alert_events(detected_at DESC);

CREATE INDEX IF NOT EXISTS idx_alerts_dedupe
    ON alert_events(meeting_id, outcome, detected_at DESC);
"""


def init_db(db_path: Path | str) -> None:
    """Initialize SQLite WAL mode and create all schema tables and indexes."""
    with connect_write(db_path) as conn:
        conn.executescript(SCHEMA_SQL)