# Phase 0 Research: FOMC Rate Decision Probabilities & Calibration

**Feature**: `001-fomc-rate-probabilities` | **Date**: 2026-12-21 | **Spec**: [spec.md](./spec.md)

## Research Tasks & Architectural Decisions

### 1. Point-in-Time (PiT) Storage: SQLite WAL + Gzipped Raw Archive

- **Decision**: Pair an immutable gzipped JSON-Lines/JSON archive (`data/archive/<source>/<YYYY>/<MM>/<batch_id>.json.gz`) with a local SQLite database configured in WAL mode (`PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL; PRAGMA foreign_keys=ON;`).
- **Rationale**:
  - Keeping raw upstream payloads in compressed immutable files ensures full walk-forward rebuilds and offline `pytest` replays can run deterministically without hitting live public endpoints.
  - SQLite in WAL mode allows concurrent readers (FastAPI `/v1/` endpoints) to serve queries without blocking during periodic ingestion or rebuild writes, achieving `<5ms` typical read latency—well inside the `<100ms` p95 budget.
  - Explicit `published_at` / `available_at` columns on macro observations and `captured_at` on market snapshots enforce point-in-time query filtering (`<= cutoff_timestamp`), preventing post-meeting macro revisions from leaking into historical walk-forward folds.
- **Alternatives considered**:
  - *PostgreSQL / TimescaleDB*: Rejected because it violates single-laptop zero-ops simplicity and adds external service management overhead.
  - *Parquet files only*: Rejected because ad-hoc filtered API reads (by meeting ID, time range, alert status) require scanning or indexing infrastructure that SQLite provides natively with ACID semantics.

### 2. Public Prediction-Market & Macroeconomic Data Normalization

- **Decision**: Implement protocol-typed adapters (`MarketSourceAdapter`, `MacroSourceAdapter`) over `httpx` for public read-only sources (e.g., public FOMC event-contract markets such as Kalshi public market endpoints / Polymarket public Gamma endpoints, plus keyless public US Treasury daily yield curve CSVs and public macro series such as ALFRED/FRED public CSVs).
- **Rationale**:
  - Public event markets often quote granular target-rate brackets (e.g., `-50 bps`, `-25 bps`, `0 bps`, `+25 bps`, or absolute target ranges like `4.25%–4.50%`). Normalizing each contract relative to the meeting's prevailing `prior_lower_bps` and `prior_upper_bps` maps any bracket structure deterministically into `{cut, hold, raise}` probabilities.
  - Tracking `raw_probability_sum` and `coverage_status` (`complete`, `partial`, `stale`, `missing`) ensures the system never silently fabricates missing market liquidity.
  - Using `httpx.BaseTransport` / `MockTransport` dependency injection keeps the entire ingestion and webhook stack 100% offline-testable in CI.
- **Alternatives considered**:
  - *CME FedWatch scraping*: Rejected because FedWatch web pages are brittle HTML/JS widgets lacking stable public REST contracts and may carry restrictive terms compared to open prediction-market REST APIs.
  - *Hardcoded single market provider*: Rejected because event-contract availability varies over historical horizons; a multi-source adapter interface supports clean fallback and historical stitching.

### 3. Statistical Modeling, Blending & Uncertainty Quantification (`scikit-learn`, `statsmodels`, `NumPy`)

- **Decision**: Use a two-stage, low-variance regularized statistical estimator built with `scikit-learn`, `statsmodels`, and `NumPy`:
  1. **Macro Feature Extraction (strictly PiT)**: Term-structure policy gap (`yield_2y - prior_midpoint`), curve slope (`yield_10y - yield_2y`), recent rate momentum (`delta_yield_2y_30d`), latest published inflation YoY (`cpi_yoy` / `core_pce_yoy`), and labor indicator (`unemployment_rate` and 3-month change). Missing values in early folds are imputed via fold-local median (`SimpleImputer` fit strictly inside each training fold).
  2. **Regularized Multinomial Model + Logit-Space Pooling**: Fit an L2-regularized multinomial logistic regression (`sklearn.linear_model.LogisticRegression`, deterministic `lbfgs` solver) on standardized macro features within the walk-forward training window to produce `p_macro(cut, hold, raise)`. When a valid `MarketSnapshot` exists, blend `p_macro` and `p_market` in log-probability space with shrinkage weighting (`log p_model ∝ w * log p_market + (1 - w) * log p_macro`), or fall back to `p_macro` alone if market odds are unavailable.
  3. **95% Confidence Intervals & Small-Sample Honesty**:
     - Per-meeting forecast 95% CIs computed via vectorized parametric/nonparametric bootstrap over training-fold residuals/resamples (`NumPy`, fixed seed).
     - Historical calibration 95% CIs computed via paired block/meeting bootstrap (`B=2000`, fixed seed) for Brier score, log score, and score differences (`model - market`), plus Wilson score intervals (`statsmodels.stats.proportion.proportion_confint(..., method="wilson")`) for reliability-diagram probability bins.
     - Explicit small-sample honesty notice injected whenever evaluated meeting count `n < 30`.
- **Rationale**:
  - Scheduled FOMC meetings occur ~8 times per year (`n` typically `30–120` over 4–15 years). High-capacity nonlinear models (e.g., deep trees or neural nets) severely overfit small tabular macro datasets. Regularized logistic regression + logit-space pooling preserves interpretability, guarantees valid probabilities summing to 1.0, executes in `<5s` for full walk-forward rebuilds on a laptop CPU, and avoids claiming artificial superiority over market odds.
- **Alternatives considered**:
  - *Gradient-boosted trees (XGBoost/LightGBM)*: Rejected due to overfitting risk on `n < 150` FOMC meetings, extra native dependencies, and poor out-of-the-box probability calibration on small samples.
  - *Unregularized `MNLogit` alone*: Rejected because near-separation on rare `raise` or `cut` regimes causes coefficient divergence without L2 shrinkage.

### 4. Walk-Forward Evaluation & Scoring Methods

- **Decision**: Evaluate historical meetings chronologically via expanding-window walk-forward validation at a fixed pre-meeting evaluation horizon (default `T - 24h`, configurable e.g. `T - 7d`). For each completed meeting $m_k$ with decision timestamp $T_k$ and cutoff $t_k = T_k - \Delta$:
  - Training set includes ONLY meetings with $T_j < t_k$.
  - Features and market snapshots include ONLY observations with `published_at <= t_k` / `captured_at <= t_k`.
  - Score both model and market using:
    - **Multi-class Brier Score**: $\frac{1}{N}\sum_{i=1}^N \sum_{c \in \{\text{cut,hold,raise}\}} (p_{i,c} - y_{i,c})^2 \in [0, 2]$ (lower is better).
    - **Multi-class Log Score (Log Loss)**: $-\frac{1}{N}\sum_{i=1}^N \ln(\text{clip}(p_{i,y_i}, 10^{-6}, 1 - 10^{-6}))$ (lower is better).
    - **Reliability Bins**: 5-bin calibration table (`[0.0, 0.2)`, `[0.2, 0.4)`, `[0.4, 0.6)`, `[0.6, 0.8)`, `[0.8, 1.0]`) with Wilson 95% CIs.
- **Rationale**:
  - Expanding-window walk-forward with explicit `published_at <= t_k` gating eliminates look-ahead bias and supports automated synthetic future-leakage tests (mutating future records after $t_k$ must yield bit-for-bit identical predictions at $t_k$).
- **Alternatives considered**:
  - *K-fold random cross-validation*: Rejected because random splits leak future macroeconomic regimes and post-meeting market distributions into earlier forecasts.

### 5. Read-Only FastAPI `/v1/` Surface & Static Jinja2 + Chart.js Dashboard

- **Decision**:
  - **API**: FastAPI application exposing strictly `GET` and `HEAD` routes under `/v1/` (`/v1/health`, `/v1/events`, `/v1/events/{meeting_id}`, `/v1/probabilities/current`, `/v1/probabilities/{meeting_id}/history`, `/v1/calibration`, `/v1/alerts`) backed by Pydantic v2 response schemas (`ConfigDict(frozen=True, extra="forbid")`) and read-only SQLite connections (`PRAGMA query_only = ON`).
  - **Static Dashboard**: Build-time Jinja2 templates rendering self-contained static HTML/CSS/JS artifacts (`dist/index.html`, `dist/assets/chart.umd.min.js`, `dist/assets/dashboard.js`, `dist/data/snapshot.json`). Chart.js is vendored locally in package static assets so the dashboard works completely offline with zero CDN dependencies and zero frontend backend. When served alongside FastAPI, it can refresh from `/v1/` endpoints or load directly from `dist/data/snapshot.json` when opened via static hosting.
- **Rationale**:
  - Strict separation of read-only `/v1/` endpoints from CLI ingestion/rebuild jobs satisfies both security hygiene and `<100ms` p95 API read latency.
  - Bundling Chart.js locally in static assets guarantees zero-backend, offline-capable rendering of per-meeting probability charts, market-vs-model comparisons, and calibration plots.
- **Alternatives considered**:
  - *React/Vite SPA*: Rejected because it introduces a Node.js build toolchain and exceeds the requested Jinja2 + Chart.js static architecture.
  - *Server-side dynamic Jinja2 rendering on every request*: Rejected because pre-rendering static HTML + JSON snapshots enables zero-backend static hosting while FastAPI serves `/v1/` JSON cleanly.

### 6. Rule-Based HMAC-Signed Webhook Alerts

- **Decision**: Evaluate sharp-move alert rules during ingestion runs by comparing the newly captured `MarketSnapshot` for each upcoming meeting against snapshots within the trailing `lookback_hours` window (default `24h`). When $|\Delta p_c| \ge \text{threshold\_pp}$ (default `0.10`) for any $c \in \{\text{cut, hold, raise}\}$ and no alert for `(meeting_id, c)` occurred within `cooldown_hours` (default `6h`):
  - Persist an immutable `alert_events` row in SQLite (containing no secret material or raw webhook URL).
  - If `FEDY_WEBHOOK_URL` and `FEDY_WEBHOOK_HMAC_SECRET` are set in runtime environment, dispatch an HTTP `POST` with deterministic UTF-8 JSON payload, `X-Fedy-Event: market.sharp_move`, `X-Fedy-Timestamp: <unix_seconds>`, and `X-Fedy-Signature: sha256=<hmac_sha256_hex(secret, f"{timestamp}.{body}")>`.
- **Rationale**:
  - Signing `"{timestamp}.{body}"` prevents payload tampering and replay attacks while keeping verification trivial for downstream consumers.
  - Storing only a sanitized target label or delivery status (`sent`, `failed`, `skipped_unconfigured`) in SQLite ensures secrets and sensitive URLs never leak through `/v1/alerts`.
- **Alternatives considered**:
  - *Unsigned webhook POSTs*: Rejected because recipients cannot verify authenticity or protect against spoofed alerts.
  - *In-app webhook subscription POST endpoint*: Rejected because `/v1/` must remain strictly read-only per project constitution.
