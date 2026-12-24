# Decision map
repo: fedy | built from: specs/001-fomc-rate-probabilities | date: 2026-12-21
root problem: Estimate cut/hold/raise probabilities for FOMC meetings from public prediction markets and economic data, compare historical calibration fairly, and serve read-only results and alerts on one laptop (AI-suggested resume project).

## D1. Preserving revision history and fast reads from changing public feeds
- Problem: Raw market quotes and economic indicators must be saved for offline replay, later economic revisions must not overwrite what was known earlier, and read queries must stay responsive while new data arrives.
- Given: Scheduled FOMC calendar metadata (`fomc_meetings`), public prediction-market feeds, and macroeconomic series subject to later revisions on a single laptop.
- Constraints, in order:
  1. Economic indicators such as inflation and employment are revised months after initial release -> breaks: a mutable table keyed only by `(series_id, reference_date)` that overwrites prior values.
  2. Rebuilding historical evaluations must run deterministically offline without re-querying live endpoints -> breaks: discarding raw upstream responses after normalization.
  3. Concurrent read requests must stay under `100ms` p95 latency even during ingestion or rebuild writes -> breaks: scanning raw compressed files on every query or holding exclusive whole-database locks.
- Decision: Immutable raw archive + point-in-time WAL vintage store — raw upstream responses are written once as content-hashed `.json.gz` files for deterministic replay, while normalized records store explicit `published_at` and `captured_at` visibility timestamps in a WAL-mode database with separate `query_only` read connections.
- Options:
  - Mutable latest-value tables — minimal schema, but destroys revision history and causes look-ahead leakage.
  - Raw archive files only — preserves provenance, but forces slow file scans for filtered API reads.
  - External client-server database — scales concurrent writes, but adds external service operations beyond single-laptop scope.
  - Immutable `.json.gz` archive + SQLite WAL vintage tables (chosen) — enables offline deterministic replay, revision isolation, and non-blocking `<5ms` reads on one machine.
- Evidence: `specs/001-fomc-rate-probabilities/spec.md` (Edge Cases, FR-003, FR-012), `specs/001-fomc-rate-probabilities/research.md` (1. Point-in-Time (PiT) Storage), `specs/001-fomc-rate-probabilities/data-model.md` (1. Storage Architecture, 2.2 `market_snapshots`, 2.3 `macro_observations`).
- Where:
  - `specs/001-fomc-rate-probabilities/spec.md::Revisions to macroeconomic data (vintage vs. revised)` - requires point-in-time vintage preservation
  - `specs/001-fomc-rate-probabilities/research.md::1. Point-in-Time (PiT) Storage: SQLite WAL + Gzipped Raw Archive` - evaluates storage alternatives and WAL rationale
  - `specs/001-fomc-rate-probabilities/data-model.md::1.1 Gzipped Raw-Data Archive (Immutable Source-of-Truth)` - defines immutable `.json.gz` batches and `raw_archive_batches`
  - `specs/001-fomc-rate-probabilities/data-model.md::1.2 SQLite WAL Database Configuration` - separates WAL write pragmas from `query_only` read connections
  - `specs/001-fomc-rate-probabilities/data-model.md::macro_observations` - keys economic observations with both `reference_date` and `published_at`

## D2. Turning diverse prediction-market contracts into comparable three-way odds
- Problem: External prediction markets quote different step sizes and rate bands, and contracts can be partial or absent; every feed must map into normalized `cut`/`hold`/`raise` probabilities without inventing missing market views.
- Given: Stored `fomc_meetings` with known prevailing target ranges (`prior_lower_bps`, `prior_upper_bps`) and raw market payloads in the immutable archive.
- Constraints, in order:
  1. Different exchanges quote relative steps (`-25 bps`, `-50 bps`) or absolute target bands (`4.25%–4.50%`), and multiple step sizes belong to the same policy direction -> breaks: hardcoding contract tickers or treating each bracket as an independent class.
  2. Distant or illiquid meetings can omit tail brackets, have unnormalized sums, or lack active contracts entirely -> breaks: assuming market quotes always sum to `1.0` or fabricating uniform odds when contracts are absent.
- Decision: Target-relative bracket aggregation with explicit coverage status — each contract's implied rate range is classified relative to the meeting's prevailing `prior_lower_bps`/`prior_upper_bps`, summed into `{cut, hold, raise}` and normalized, while recording `raw_probability_sum` and `coverage_status` (`complete`, `partial`, `stale`, `missing`).
- Options:
  - Fixed per-exchange label mapping — breaks whenever target rate levels shift or exchanges change bracket granularity.
  - Silent uniform imputation on missing markets — avoids null handling, but fabricates market consensus where none exists.
  - Target-relative bracket aggregation with `raw_probability_sum` and `coverage_status` (chosen) — handles arbitrary bands uniformly and surfaces incomplete or missing markets explicitly.
- Evidence: `specs/001-fomc-rate-probabilities/spec.md` (User Story 1, Edge Cases, FR-002), `specs/001-fomc-rate-probabilities/research.md` (2. Public Prediction-Market & Macroeconomic Data Normalization), `specs/001-fomc-rate-probabilities/data-model.md` (2.1 `fomc_meetings`, 2.2 `market_snapshots`).
- Where:
  - `specs/001-fomc-rate-probabilities/spec.md::Incomplete or illiquid prediction-market brackets` - mandates deterministic bracket aggregation and coverage flagging
  - `specs/001-fomc-rate-probabilities/research.md::2. Public Prediction-Market & Macroeconomic Data Normalization` - details relative bracket normalization and adapter boundary
  - `specs/001-fomc-rate-probabilities/data-model.md::prior_lower_bps` - anchor rate bound on `fomc_meetings` for relative classification
  - `specs/001-fomc-rate-probabilities/data-model.md::coverage_status` - records `complete`, `partial`, `stale`, or `missing` quality state

## D3. Evaluating historical forecasts without future-information leakage
- Problem: Past meetings must be scored using strictly the economic releases and market quotes publicly available before each meeting's decision cutoff, preventing revised figures or future rate regimes from leaking backward.
- Given: Timestamped `fomc_meetings` (`decision_timestamp`), `market_snapshots` (`captured_at`), and `macro_observations` (`published_at`).
- Constraints, in order:
  1. Monetary policy regimes evolve sequentially, so training on later meetings leaks future cycle behavior into earlier predictions -> breaks: random k-fold cross-validation or an in-sample full-history fit.
  2. Global scalers, imputers, or queries keyed only by `reference_date` allow later data revisions and future distribution statistics to leak into past folds -> breaks: dataset-wide preprocessing or unfiltered time-series lookups.
- Decision: Expanding-window walk-forward isolation with causal timestamp cutoffs — for each completed meeting `m_k` at cutoff `t_k = T_k - delta`, training uses only meetings with `T_j < t_k`, storage queries filter strictly by `published_at <= t_k` and `captured_at <= t_k`, and missing-value imputation is fit inside each training fold.
- Options:
  - Random k-fold cross-validation — maximizes fold size, but leaks future monetary regimes backward.
  - Walk-forward evaluation with global imputation/scaling — leaks future feature distributions into early folds.
  - Expanding-window walk-forward with strict `<= cutoff` filtering and fold-local imputation (chosen) — guarantees causality verifiable by mutating post-cutoff rows and checking bit-for-bit forecast invariance.
- Evidence: `specs/001-fomc-rate-probabilities/spec.md` (User Story 2, FR-005, SC-003), `specs/001-fomc-rate-probabilities/research.md` (3. Statistical Modeling, 4. Walk-Forward Evaluation & Scoring Methods), `specs/001-fomc-rate-probabilities/data-model.md` (2.3 `macro_observations`), `specs/001-fomc-rate-probabilities/tasks.md` (T014, T020, T031).
- Where:
  - `specs/001-fomc-rate-probabilities/spec.md::SC-003` - defines synthetic future-leakage invariance test requirement
  - `specs/001-fomc-rate-probabilities/research.md::4. Walk-Forward Evaluation & Scoring Methods` - specifies `T_j < t_k` training isolation and `<= t_k` data cutoffs
  - `specs/001-fomc-rate-probabilities/data-model.md::published_at <= t_cut` - enforces vintage-safe macro lookup boundary
  - `specs/001-fomc-rate-probabilities/tasks.md::src/fedy/modeling/walk_forward.py` - orchestrates expanding-window historical rebuilds

## D4. Combining sparse macro data with market odds when markets may be missing
- Problem: Noisy macroeconomic indicators and optional market-implied odds must produce a single normalized `cut`/`hold`/`raise` distribution that does not overfit ~8 meetings per year and still produces estimates when market quotes are unavailable.
- Given: Strictly causal macro feature vectors per meeting and an optional point-in-time `MarketSnapshot`.
- Constraints, in order:
  1. FOMC meetings occur only ~8 times per year (`n` typically 30–150), so high-capacity nonlinear models overfit and unregularized fits diverge on rare rate-hike/cut regimes -> breaks: tree ensembles, neural networks, or unregularized multinomial regression.
  2. Market contracts can be missing or stale for distant upcoming meetings -> breaks: estimators that require a market price column or fail when `market_snapshot_id` is null.
- Decision: L2-regularized multinomial model with logit-space pooling and macro-only fallback — an L2-regularized multinomial model produces `macro_only` probabilities from causal macro features, blends them with `p_market` in log-probability space (`w * log p_market + (1 - w) * log p_macro`) and renormalizes, falling back directly to `macro_only` (`market_missing`) when no market snapshot exists.
- Options:
  - Pure prediction-market pass-through — trivial, but provides no independent statistical estimate and fails without active contracts.
  - High-capacity nonlinear ensembles (e.g. boosted trees) — expressive on large tables, but overfit `n < 150` FOMC histories and slow rebuilds.
  - L2-regularized multinomial model + logit-space pooling with `macro_only` fallback (chosen) — controls variance on small samples, guarantees normalized outputs, runs in seconds, and degrades cleanly without market data.
- Evidence: `specs/001-fomc-rate-probabilities/spec.md` (User Story 1, FR-004), `specs/001-fomc-rate-probabilities/research.md` (3. Statistical Modeling, Blending & Uncertainty Quantification), `specs/001-fomc-rate-probabilities/data-model.md` (2.4 `probability_estimates`), `specs/001-fomc-rate-probabilities/tasks.md` (T022).
- Where:
  - `specs/001-fomc-rate-probabilities/spec.md::FR-004` - requires combining market and macro inputs into normalized `{cut, hold, raise}`
  - `specs/001-fomc-rate-probabilities/research.md::3. Statistical Modeling, Blending & Uncertainty Quantification` - explains L2 multinomial model and log-probability blending
  - `specs/001-fomc-rate-probabilities/data-model.md::probability_estimates` - stores blended estimates alongside `macro_only_*` and nullable `market_snapshot_id`
  - `specs/001-fomc-rate-probabilities/tasks.md::src/fedy/modeling/estimator.py` - implements regularized model, logit blend, and macro-only fallback

## D5. Measuring calibration fairly on small samples without undefined scores or overclaiming
- Problem: Model and market probabilities must be compared across historical meetings even when a forecaster assigns zero probability, while communicating sampling uncertainty and avoiding false claims of beating the market on small histories.
- Given: Out-of-sample walk-forward `{cut, hold, raise}` predictions from both model and market alongside realized outcomes across `n` historical meetings.
- Constraints, in order:
  1. Assigning `0.0` to a realized outcome makes log score `-infinity`, and asymmetric clipping tilts model-vs-market comparisons -> breaks: unclipped log loss or model-only probability clipping.
  2. Small meeting counts (~8/year) make point score differences noisy -> breaks: reporting bare Brier/log point scores without confidence intervals or sample-size warnings.
- Decision: Symmetrically clipped proper scoring with paired bootstrap/Wilson 95% CIs and small-sample honesty gating — identical `1e-6` epsilon clipping is applied to both model and market for multi-class Brier and log scores, fixed-seed paired bootstrap (`B=2000`) and Wilson intervals attach 95% CIs to scores, diffs, and 5 reliability bins, and `sample_size < 30` injects a mandatory `small_sample_notice`.
- Options:
  - Classification accuracy / hit rate — ignores probability magnitude and calibration sharpness.
  - Unclipped point scores without uncertainty bounds — fails on `0.0` probabilities and presents noisy small-sample differences as conclusive.
  - Symmetrically clipped Brier + log scores, paired bootstrap & Wilson 95% CIs, and `n < 30` honesty gate (chosen) — strictly proper, numerically safe, deterministic via fixed seed, and explicitly communicates limited statistical power.
- Evidence: `specs/001-fomc-rate-probabilities/spec.md` (User Story 2, Edge Cases, FR-006, FR-007, SC-004), `specs/001-fomc-rate-probabilities/research.md` (3. Statistical Modeling, 4. Walk-Forward Evaluation & Scoring Methods), `specs/001-fomc-rate-probabilities/data-model.md` (2.5 `calibration_runs`, `calibration_meeting_scores`, & `calibration_bins`), `specs/001-fomc-rate-probabilities/contracts/openapi-v1.yaml` (`CalibrationResponse`).
- Where:
  - `specs/001-fomc-rate-probabilities/spec.md::Extreme or near-zero probabilities in log score` - mandates identical epsilon clipping for model and market
  - `specs/001-fomc-rate-probabilities/spec.md::SC-004` - requires 95% CIs and small-sample honesty notice when `n < 30`
  - `specs/001-fomc-rate-probabilities/data-model.md::calibration_runs` - stores aggregate Brier/log diffs, `epsilon_clip`, and `small_sample_notice`
  - `specs/001-fomc-rate-probabilities/data-model.md::calibration_bins` - stores 5-bin reliability counts and Wilson 95% CI bounds
  - `specs/001-fomc-rate-probabilities/contracts/openapi-v1.yaml::CalibrationResponse` - enforces `is_small_sample`, `small_sample_notice`, and `ScoreWithCI` fields

## D6. Delivering fast read-only queries and a standalone browser view on one laptop
- Problem: Users and API clients need sub-100ms reads and a browser dashboard with zero interactive backend or trading surface, even though full historical rebuilds take seconds of compute.
- Given: Materialized `probability_estimates`, `calibration_runs`, and `alert_events` persisted in SQLite WAL.
- Constraints, in order:
  1. Running walk-forward fitting and bootstrap resampling inside HTTP handlers exceeds the `<100ms` p95 latency budget -> breaks: on-demand statistical computation per API request.
  2. Requiring a stateful frontend server or external CDN scripts breaks zero-backend offline portability -> breaks: dynamic server-rendered pages per request or an SPA needing a frontend backend.
  3. Exposing write endpoints on the HTTP service conflicts with strict non-trading, read-only guarantees -> breaks: mutable REST endpoints on `/v1/`.
- Decision: Batch-materialized WAL serving with `GET`/`HEAD`-only API and build-time static snapshot bundle — offline CLI commands (`ingest`, `rebuild`, `build-dashboard`) precompute indexed tables and export self-contained static HTML, snapshot JSON, and vendored chart assets, while the HTTP API opens SQLite with `PRAGMA query_only = ON` and exposes strictly `GET`/`HEAD` `/v1/` routes.
- Options:
  - Compute-on-request API + dynamic per-request HTML rendering — blows latency budgets and couples read availability to compute paths.
  - Separate SPA frontend server + read-write REST API — adds multi-process ops and mutating attack surface.
  - Offline batch materialization + `GET`/`HEAD` `query_only` `/v1/` API + self-contained static snapshot bundle (chosen) — isolates compute from serving, meets `<100ms` p95 reads, and runs the UI purely from static files.
- Evidence: `specs/001-fomc-rate-probabilities/spec.md` (User Story 4, FR-008, FR-010, FR-011, SC-001), `specs/001-fomc-rate-probabilities/plan.md` (Constitution Check, Project Structure), `specs/001-fomc-rate-probabilities/research.md` (5. Read-Only FastAPI `/v1/` Surface & Static Jinja2 + Chart.js Dashboard), `specs/001-fomc-rate-probabilities/contracts/openapi-v1.yaml` (`paths`).
- Where:
  - `specs/001-fomc-rate-probabilities/spec.md::FR-010` - requires zero-backend static dashboard with CIs and notices
  - `specs/001-fomc-rate-probabilities/research.md::5. Read-Only FastAPI `/v1/` Surface & Static Jinja2 + Chart.js Dashboard` - specifies `GET`/`HEAD` `/v1/` routes, `query_only`, and static snapshot bundle
  - `specs/001-fomc-rate-probabilities/contracts/openapi-v1.yaml::paths:` - defines the 7 read-only `/v1/` `get` endpoints
  - `specs/001-fomc-rate-probabilities/tasks.md::src/fedy/api/app.py` - builds the read-only HTTP app (`GET`/`HEAD` only)
  - `specs/001-fomc-rate-probabilities/tasks.md::src/fedy/dashboard/builder.py` - exports static HTML, vendored assets, and `data/snapshot.json`

## D7. Detecting abrupt market repricing without alert storms, crashes, or leaked secrets
- Problem: Subscribers must be notified when market probabilities jump sharply, without firing duplicate alerts on repeated polls, halting ingestion on delivery errors, or exposing notification targets and signing keys through the read-only API.
- Given: Sequential `market_snapshots` per upcoming meeting and a public `GET /v1/alerts` endpoint.
- Constraints, in order:
  1. Polling repeatedly while a single jump stays inside the 24-hour lookback window would re-trigger the same move every cycle -> breaks: stateless threshold checks without cooldown state.
  2. Outbound webhook timeouts or 5xx errors must not abort probability ingestion or lose the audit record -> breaks: failing the ingestion pipeline on delivery errors.
  3. Recipients must verify payload authenticity, yet `/v1/alerts` and the SQLite database must never expose webhook URLs or signing keys -> breaks: unsigned webhooks or storing target URLs/secrets in `alert_events`.
- Decision: Windowed baseline diffing with per-(meeting, outcome) cooldown and secret-free signed dispatch — each batch compares the new snapshot against the earliest snapshot in `lookback_hours`, suppresses triggers if `(meeting_id, outcome)` alerted within `cooldown_hours`, persists a secret-free `alert_events` row (`sent`, `failed`, or `skipped_unconfigured`), and signs `"{timestamp}.{body}"` with runtime-env `HMAC-SHA256` over bounded retries.
- Options:
  - Stateless per-poll threshold check — floods subscribers on every poll while the move remains in the lookback window.
  - Store subscriber webhook URLs/secrets in DB via API — violates read-only `/v1/` surface and risks credential leakage.
  - Lookback baseline diff + `(meeting_id, outcome)` cooldown + secret-free `alert_events` log + env-only HMAC-SHA256 bounded-retry dispatch (chosen) — prevents alert storms, isolates delivery failures, and keeps credentials strictly in runtime env.
- Evidence: `specs/001-fomc-rate-probabilities/spec.md` (User Story 3, Edge Cases, FR-009, SC-006), `specs/001-fomc-rate-probabilities/research.md` (6. Rule-Based HMAC-Signed Webhook Alerts), `specs/001-fomc-rate-probabilities/data-model.md` (2.6 `alert_events`), `specs/001-fomc-rate-probabilities/contracts/webhook-alert-v1.md` (Trigger Rule, Headers, Signature Verification Algorithm).
- Where:
  - `specs/001-fomc-rate-probabilities/spec.md::Alert channel failure` - mandates recording alert events even when delivery fails
  - `specs/001-fomc-rate-probabilities/research.md::6. Rule-Based HMAC-Signed Webhook Alerts` - details lookback diff, cooldown, and `"{timestamp}.{body}"` HMAC signing
  - `specs/001-fomc-rate-probabilities/data-model.md::alert_events` - persists alert history and `delivery_status` without secrets or URLs
  - `specs/001-fomc-rate-probabilities/contracts/webhook-alert-v1.md::## Trigger Rule` - specifies deterministic baseline comparison and cooldown rule
  - `specs/001-fomc-rate-probabilities/contracts/webhook-alert-v1.md::## Signature Verification Algorithm (Recipient)` - defines replay-window and constant-time HMAC verification
