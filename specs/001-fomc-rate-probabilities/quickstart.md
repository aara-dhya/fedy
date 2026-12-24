# Quickstart Validation Guide: `fedy`

**Feature**: `001-fomc-rate-probabilities` | **Spec**: [spec.md](./spec.md) | **Plan**: [plan.md](./plan.md)

This guide defines the end-to-end validation scenarios proving the system satisfies all functional,
statistical, performance, and governance requirements after implementation.

## Prerequisites

- Python `3.11+`
- `uv` (or `pip`) with project dependencies installed (`fastapi`, `pydantic>=2`, `scikit-learn`, `statsmodels`, `numpy`, `jinja2`, `httpx`, plus dev tools `ruff`, `mypy`, `pytest`)
- No live network access or secrets required for offline validation

## 1. Static Quality Gates

Verify strict formatting, linting, and type-checking pass with zero errors:

```bash
ruff check src tests
ruff format --check src tests
mypy --strict src tests
```

Expected: Exit code `0` with zero diagnostics.

## 2. Offline CI Test Suite (Anti-Leak, Determinism, Contracts)

Run the full `pytest` suite completely offline (no network, mocked HTTP transports):

```bash
pytest -q
```

Expected verification coverage:
- **Future-leak test**: Mutating macro observations or market snapshots after meeting cutoff `t_k` produces bit-for-bit identical model predictions for `t_k`.
- **Determinism test**: Running full walk-forward rebuild twice over identical gzipped archive inputs produces identical probabilities, Brier/log scores, and 95% CIs.
- **API & Webhook contract tests**: All `/v1/` endpoints validate against [openapi-v1.yaml](./contracts/openapi-v1.yaml) with no mutating routes; webhook alert signatures verify per [webhook-alert-v1.md](./contracts/webhook-alert-v1.md).

## 3. Walk-Forward Rebuild Performance (`<60s` Budget)

Run a full point-in-time rebuild from the gzipped raw-data archive into SQLite WAL and measure
wall-clock runtime on a single laptop CPU:

```bash
fedy rebuild --archive-dir tests/fixtures/archive --db-path /tmp/fedy_val.sqlite
```

Expected:
- Completes in `<60s`.
- SQLite DB runs in `WAL` mode (`PRAGMA journal_mode` returns `wal`).
- Calibration summary includes multi-class Brier score, log score, 95% CIs, and small-sample honesty notice when `n < 30`.

## 4. Static Jinja2 + Chart.js Dashboard Build

Generate the zero-backend static dashboard from SQLite outputs:

```bash
fedy build-dashboard --db-path /tmp/fedy_val.sqlite --out-dir /tmp/fedy_dist
```

Expected:
- Outputs `/tmp/fedy_dist/index.html`, local Chart.js asset, dashboard script, and precomputed snapshot JSON.
- Opening `/tmp/fedy_dist/index.html` renders per-meeting probability charts, market-vs-model comparisons, calibration plots with 95% CIs, and small-sample honesty notices with zero external CDN or backend dependency.

## 5. Read-Only `/v1/` API Latency (`<100ms` p95 Budget)

Start the read-only FastAPI server against the populated WAL database:

```bash
FEDY_DB_PATH=/tmp/fedy_val.sqlite uvicorn fedy.api.app:create_app --factory --host 127.0.0.1 --port 8000
```

Query endpoints and verify `<100ms` p95 latency and read-only enforcement:
- `GET http://127.0.0.1:8000/v1/health` -> `200 OK`
- `GET http://127.0.0.1:8000/v1/events` -> `200 OK`
- `GET http://127.0.0.1:8000/v1/probabilities/current` -> `200 OK`
- `GET http://127.0.0.1:8000/v1/calibration` -> `200 OK`
- `GET http://127.0.0.1:8000/v1/alerts` -> `200 OK`
- `POST http://127.0.0.1:8000/v1/events` -> `405 Method Not Allowed`

## 6. Rule-Based HMAC-Signed Webhook Alert Verification

Trigger alert evaluation against a synthetic sharp-move fixture with runtime env configuration
(never committed):

```bash
FEDY_WEBHOOK_URL=http://127.0.0.1:9001/hook \
FEDY_WEBHOOK_HMAC_SECRET=local-test-secret \
fedy evaluate-alerts --db-path /tmp/fedy_val.sqlite
```

Expected:
- Single sharp move (`>= 10` percentage points in 24h) emits one `alert_events` row and one signed `POST` containing `X-Fedy-Signature: sha256=...` and `X-Fedy-Timestamp`.
- Re-running within cooldown (`6h`) produces zero duplicate alerts.
- `GET /v1/alerts` returns the event without exposing `FEDY_WEBHOOK_URL` or `FEDY_WEBHOOK_HMAC_SECRET`.
