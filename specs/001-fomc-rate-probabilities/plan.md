# Implementation Plan: FOMC Rate Decision Probabilities & Calibration

**Branch**: `001-fomc-rate-probabilities` | **Date**: 2026-12-21 | **Spec**: [spec.md](./spec.md)
**Input**: Feature specification from `/specs/001-fomc-rate-probabilities/spec.md`

## Summary

`fedy` estimates `cut`/`hold`/`raise` probabilities for each upcoming US Federal Reserve (FOMC)
meeting by normalizing public prediction-market odds and combining them with free public
macroeconomic series (Treasury yields, inflation, and employment) via a low-variance,
point-in-time statistical pipeline (`scikit-learn`, `statsmodels`, `NumPy`). Raw responses are
stored in an immutable gzipped archive and normalized into SQLite in WAL mode with strict
publication-timestamp gating. Walk-forward out-of-sample evaluation scores both the model and the
market using Brier score, log score, and calibration bins with 95% confidence intervals and
small-sample honesty notices. Results are served via a read-only FastAPI `/v1/` REST API and a
static Jinja2 + Chart.js dashboard, alongside rule-based HMAC-SHA256 signed webhook alerts for
sharp market moves.

## Technical Context

**Language/Version**: Python 3.11+ (strict typing with `mypy --strict`, linting/formatting with `ruff`, boundary validation with Pydantic v2)
**Primary Dependencies**: `fastapi`, `uvicorn`, `pydantic>=2`, `pydantic-settings`, `httpx`, `scikit-learn`, `statsmodels`, `numpy`, `jinja2`
**Storage**: SQLite in WAL mode (`PRAGMA journal_mode=WAL`) + gzipped raw-data archive (`data/archive/<source>/<YYYY>/<MM>/<batch_id>.json.gz`)
**Testing**: `pytest` (offline-first CI with `httpx.MockTransport`, FastAPI `TestClient`, synthetic future-leak tests, determinism checks, and OpenAPI/HMAC contract tests)
**Target Platform**: Single standard laptop CPU (Linux/macOS) for rebuilds, static dashboard generation, and FastAPI serving
**Project Type**: Single Python package (`src/fedy`) with CLI worker commands, read-only FastAPI REST service, and build-time static Jinja2 + Chart.js dashboard
**Performance Goals**: `<100ms` p95 latency for all read-only `/v1/` API endpoints; `<60s` full walk-forward rebuild on a single laptop CPU
**Constraints**: Public data only; zero committed secrets (runtime env-only webhook URL/HMAC secret); strictly read-only `/v1/` routes (no trading, no order execution, no superiority claims); offline-capable static dashboard (Chart.js vendored locally)
**Scale/Scope**: ~8 scheduled FOMC meetings per year (~30–150 historical meetings + 4–8 upcoming meetings), low-frequency polling snapshots, 7 read-only `/v1/` endpoints, 1 static dashboard site

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle / Gate | Pre-Design Status | Post-Design Verification |
|------------------|-------------------|--------------------------|
| **I. Strict Code Quality & Zero Committed Secrets** (`Python 3.11+`, `ruff`, `mypy --strict`, Pydantic v2 boundaries, env-only secrets) | PASS | PASS — All ingestion payloads, SQLite DTOs, `/v1/` responses, config settings, and webhook payloads use strict Pydantic v2 models; `FEDY_WEBHOOK_URL` and `FEDY_WEBHOOK_HMAC_SECRET` are runtime env-only and never persisted in SQLite (`alert_events`). |
| **II. Offline-First & Deterministic Testing** (`pytest` offline, future-leak, determinism, mocked-HTTP/API contract tests) | PASS | PASS — All HTTP adapters accept injected `httpx.BaseTransport`; gzipped archive enables deterministic offline replay; `published_at <= cutoff` / `captured_at <= cutoff` PiT queries verified by future-poisoning tests; OpenAPI v1 and HMAC contracts explicitly specified. |
| **III. Transparent Read-Only UX & Statistical Honesty** (read-only `/v1/` API, zero-backend static dashboard, 95% CIs, small-sample honesty notice) | PASS | PASS — FastAPI exposes only `GET`/`HEAD` endpoints under `/v1/`; Jinja2 renders self-contained static HTML with locally vendored Chart.js; 95% CIs (bootstrap + Wilson) and `n < 30` small-sample notices are mandatory schema fields. |
| **IV. Single-Laptop Performance Budgets** (`<100ms` p95 API reads, `<60s` full walk-forward rebuild) | PASS | PASS — SQLite WAL with covering indexes + `PRAGMA query_only = ON` serves precomputed tables in `<5ms`; regularized logistic regression + vectorized NumPy bootstrap (`B=1000–2000`) completes walk-forward rebuild in `<5s–15s`. |

## Project Structure

### Documentation (this feature)

```text
specs/001-fomc-rate-probabilities/
├── plan.md                         # This file (/speckit-plan output)
├── research.md                     # Phase 0 output: architecture & statistical decisions
├── data-model.md                   # Phase 1 output: SQLite WAL schema, archive & Pydantic entities
├── quickstart.md                   # Phase 1 output: offline validation & performance guide
├── contracts/
│   ├── openapi-v1.yaml             # Phase 1 output: read-only /v1/ REST OpenAPI 3.1 contract
│   └── webhook-alert-v1.md         # Phase 1 output: HMAC-SHA256 sharp-move webhook contract
└── tasks.md                        # Phase 2 output (/speckit-tasks - not created here)
```

### Source Code (repository root)

```text
pyproject.toml                      # Python 3.11+, ruff, mypy --strict, pytest config
src/
└── fedy/
    ├── __init__.py
    ├── config.py                   # Pydantic v2 settings (paths, thresholds, env-only webhook/HMAC)
    ├── cli.py                      # CLI: ingest, rebuild, evaluate-alerts, build-dashboard, serve
    ├── models/
    │   ├── __init__.py
    │   ├── domain.py               # FOMCMeeting, MarketSnapshot, MacroObservation, ProbabilityEstimate
    │   ├── calibration.py          # CalibrationRun, CalibrationMeetingScore, CalibrationBin, CIs
    │   ├── alerts.py               # SharpMoveAlert, WebhookAlertPayload
    │   └── api.py                  # Frozen Pydantic v2 /v1/ response schemas
    ├── storage/
    │   ├── __init__.py
    │   ├── archive.py              # Immutable .json.gz archive writer/reader + SHA-256 verification
    │   ├── db.py                   # SQLite WAL connection factory & schema initialization
    │   └── repository.py           # Point-in-time queries & read-only API query helpers
    ├── ingest/
    │   ├── __init__.py
    │   ├── calendar.py             # FOMC meeting calendar loader/updater
    │   ├── markets.py              # Public prediction-market adapters + {cut,hold,raise} normalizer
    │   └── macro.py                # Public Treasury yield, inflation & employment adapters (PiT vintage)
    ├── modeling/
    │   ├── __init__.py
    │   ├── features.py             # Strictly point-in-time macro feature builder (published_at <= cutoff)
    │   ├── estimator.py            # Regularized multinomial logistic model + logit-space market blend
    │   ├── intervals.py            # Fixed-seed NumPy bootstrap & statsmodels Wilson 95% CIs
    │   ├── scoring.py              # Multi-class Brier score, clipped log score, reliability bins
    │   └── walk_forward.py         # Expanding-window walk-forward rebuild & small-sample honesty engine
    ├── alerts/
    │   ├── __init__.py
    │   ├── rules.py                # Sharp-move detection & per-(meeting, outcome) cooldown dedupe
    │   └── webhook.py              # HMAC-SHA256 signer & bounded-retry httpx dispatcher
    ├── dashboard/
    │   ├── __init__.py
    │   ├── builder.py              # Jinja2 static HTML + snapshot JSON generator
    │   ├── templates/
    │   │   └── index.html.j2       # Static dashboard template (charts, comparisons, calibration, CIs)
    │   └── static/
    │       ├── chart.umd.min.js    # Locally vendored Chart.js (offline, zero-CDN)
    │       ├── dashboard.js        # Per-meeting, market-vs-model & calibration plot rendering
    │       └── styles.css          # Dashboard styling & small-sample honesty notice banner
    └── api/
        ├── __init__.py
        ├── app.py                  # Read-only FastAPI app factory (GET/HEAD only)
        └── routes_v1.py            # /v1/health, /v1/events, /v1/probabilities, /v1/calibration, /v1/alerts

tests/
├── fixtures/                       # Deterministic gzipped archive fixtures & synthetic market/macro JSON
├── unit/
│   ├── test_future_leak.py         # Future-poisoning tests for features & walk-forward cutoffs
│   ├── test_determinism.py         # Bit-for-bit reproducible rebuild & bootstrap seed checks
│   ├── test_bracket_mapping.py     # Granular market rate-range -> {cut, hold, raise} normalization
│   └── test_scoring_and_cis.py     # Brier, clipped log score, Wilson & bootstrap 95% CIs
├── integration/
│   ├── test_offline_rebuild.py     # Full archive -> SQLite WAL walk-forward rebuild & <60s check
│   ├── test_alerts_and_hmac.py     # Sharp-move rule, cooldown deduplication & mocked webhook delivery
│   └── test_dashboard_build.py     # Static Jinja2 + Chart.js output & small-sample notice rendering
└── contract/
    ├── test_api_v1_contract.py     # FastAPI TestClient vs openapi-v1.yaml, read-only 405 & <100ms check
    └── test_webhook_contract.py    # Canonical JSON & HMAC-SHA256 signature verification contract
```

**Structure Decision**: Single Python package layout (`src/fedy/...` + `tests/...`) cleanly isolates
storage, ingestion, statistical modeling, alert dispatch, static dashboard generation, and the
read-only `/v1/` FastAPI layer without multi-service overhead.

## Complexity Tracking

No constitution violations or exceptions required.
