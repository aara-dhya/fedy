---

description: "Executable task list for FOMC Rate Decision Probabilities & Calibration"
---

# Tasks: FOMC Rate Decision Probabilities & Calibration

**Input**: Design documents from `/specs/001-fomc-rate-probabilities/`

**Prerequisites**: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/openapi-v1.yaml`, `contracts/webhook-alert-v1.md`, `quickstart.md`

**Tests**: Included across all user stories per Constitution Principle II (offline-first `pytest` CI with future-leak, determinism, and mocked-HTTP/API contract tests).

**Organization**: Tasks are grouped by user story (`US1`–`US4`) to enable independent implementation, testing, and incremental delivery.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: User story label (`US1`, `US2`, `US3`, `US4`) — omitted for Setup, Foundational, and Polish phases
- Exact file paths included in every task

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Initialize Python 3.11+ project configuration, directory structure, secret-hygiene rules, and deterministic offline test fixtures.

- [ ] T001 Create project directory layout (`src/fedy/...`, `tests/...`) per `plan.md`
- [ ] T002 Create `pyproject.toml` with Python 3.11+ requirement, runtime dependencies (`fastapi`, `uvicorn`, `pydantic>=2`, `pydantic-settings`, `httpx`, `scikit-learn`, `statsmodels`, `numpy`, `jinja2`), and strict `ruff`, `mypy --strict`, and `pytest` configuration
- [ ] T003 [P] Create `.gitignore` blocking `.env*`, credential/key files, `*.sqlite*`, `data/`, and `dist/` artifacts per Constitution Principle I
- [X] T004 [P] Create offline deterministic test fixtures (synthetic FOMC calendar, market contract JSON payloads, macro vintage JSON/CSV payloads, and gzipped archive samples) under `tests/fixtures/`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core storage, archive provenance, configuration, Pydantic v2 schemas, and read-only FastAPI/CLI skeletons required by all user stories.

**⚠️ CRITICAL**: No user story work can begin until this phase is complete.

- [ ] T005 Implement Pydantic v2 settings in `src/fedy/config.py` loading paths, lookback/threshold/cooldown defaults, `small_sample_threshold=30`, and env-only `FEDY_WEBHOOK_URL` / `FEDY_WEBHOOK_HMAC_SECRET`
- [ ] T006 Implement SQLite WAL connection factory (`WAL`, `synchronous=NORMAL`, `foreign_keys=ON`, read-only `PRAGMA query_only=ON`) and full DDL/index initialization in `src/fedy/storage/db.py` per [data-model.md](./data-model.md) (`raw_archive_batches`, `fomc_meetings`, `market_snapshots`, `macro_observations`, `probability_estimates`, `calibration_runs`, `calibration_meeting_scores`, `calibration_bins`, `alert_events`)
- [ ] T007 [P] Implement immutable gzipped `.json.gz` raw-data archive writer/reader and SHA-256 verification in `src/fedy/storage/archive.py` enforcing [data-model.md](./data-model.md) constraints for `ArchiveBatchManifest.batch_id`, `ArchiveBatchManifest.source`, `ArchiveBatchManifest.fetched_at`, `ArchiveBatchManifest.relative_path`, `ArchiveBatchManifest.sha256`, and `ArchiveBatchManifest.record_count`
- [ ] T008 [P] Implement core Pydantic v2 domain models in `src/fedy/models/domain.py` enforcing [data-model.md](./data-model.md) constraints for `FOMCMeeting.meeting_id`, `FOMCMeeting.meeting_date`, `FOMCMeeting.decision_timestamp`, `FOMCMeeting.status`, `FOMCMeeting.is_scheduled`, `FOMCMeeting.prior_lower_bps`, `FOMCMeeting.prior_upper_bps`, `FOMCMeeting.realized_lower_bps`, `FOMCMeeting.realized_upper_bps`, `FOMCMeeting.realized_outcome`; `MarketSnapshot.snapshot_id`, `MarketSnapshot.meeting_id`, `MarketSnapshot.source`, `MarketSnapshot.captured_at`, `MarketSnapshot.p_cut`, `MarketSnapshot.p_hold`, `MarketSnapshot.p_raise`, `MarketSnapshot.raw_probability_sum`, `MarketSnapshot.coverage_status`, `MarketSnapshot.archive_batch_id`; `MacroObservation.observation_id`, `MacroObservation.series_id`, `MacroObservation.category`, `MacroObservation.reference_date`, `MacroObservation.published_at`, `MacroObservation.value`, `MacroObservation.source`, `MacroObservation.archive_batch_id`; and `ProbabilityEstimate.estimate_id`, `ProbabilityEstimate.meeting_id`, `ProbabilityEstimate.as_of`, `ProbabilityEstimate.horizon_label`, `ProbabilityEstimate.p_cut`, `ProbabilityEstimate.p_hold`, `ProbabilityEstimate.p_raise`, `ProbabilityEstimate.ci_cut_low`, `ProbabilityEstimate.ci_cut_high`, `ProbabilityEstimate.ci_hold_low`, `ProbabilityEstimate.ci_hold_high`, `ProbabilityEstimate.ci_raise_low`, `ProbabilityEstimate.ci_raise_high`, `ProbabilityEstimate.macro_only_cut`, `ProbabilityEstimate.macro_only_hold`, `ProbabilityEstimate.macro_only_raise`, `ProbabilityEstimate.market_snapshot_id`, `ProbabilityEstimate.model_version`, `ProbabilityEstimate.feature_freshness_status`, `ProbabilityEstimate.is_current`
- [ ] T009 [P] Implement frozen Pydantic v2 `/v1/` API response schemas in `src/fedy/models/api.py` matching [openapi-v1.yaml](./contracts/openapi-v1.yaml)
- [ ] T010 Implement SQLite repository read/write operations in `src/fedy/storage/repository.py` supporting point-in-time filtering (`published_at <= cutoff`, `captured_at <= cutoff`) and indexed read-only queries
- [ ] T011 Create read-only FastAPI app factory (`GET`/`HEAD` only) in `src/fedy/api/app.py` and `/v1/health` endpoint in `src/fedy/api/routes_v1.py`
- [ ] T012 Create CLI entrypoint skeleton in `src/fedy/cli.py` with subcommand routing (`ingest`, `rebuild`, `evaluate-alerts`, `build-dashboard`, `serve`)

**Checkpoint**: Foundation ready — user story implementation can now begin.

---

## Phase 3: User Story 1 - View Upcoming Meeting Rate Probabilities (Priority: P1) 🎯 MVP

**Goal**: Ingest public prediction-market prices and free macroeconomic data (Treasury yields, inflation, employment), compute statistical `{cut, hold, raise}` probability estimates with 95% CIs (with macro-only fallback when market odds are missing), and serve upcoming meeting probabilities via read-only `/v1/` endpoints.

**Independent Test**: Run mocked-HTTP ingestion into the gzipped archive and SQLite WAL, execute estimation, and query `GET /v1/events`, `GET /v1/events/{meeting_id}`, `GET /v1/probabilities/current`, and `GET /v1/probabilities/{meeting_id}/history` to confirm normalized probabilities, 95% CIs, missing-market fallback, and `<100ms` p95 latency.

### Tests for User Story 1 ⚠️

> **NOTE: Write these tests FIRST and ensure they FAIL before implementing US1 modules.**

- [ ] T013 [P] [US1] Write unit tests for granular prediction-market bracket mapping to `{cut, hold, raise}` and `coverage_status` flags in `tests/unit/test_bracket_mapping.py`
- [ ] T014 [P] [US1] Write synthetic future-leak unit tests verifying `features.py` and snapshot lookups ignore observations with `published_at > cutoff` or `captured_at > cutoff` in `tests/unit/test_future_leak.py`
- [ ] T015 [P] [US1] Write `/v1/` API contract tests (`GET /v1/health`, `/v1/events`, `/v1/events/{meeting_id}`, `/v1/probabilities/current`, `/v1/probabilities/{meeting_id}/history`, `405` on mutating methods, `<100ms` read check) in `tests/contract/test_api_v1_contract.py`
- [ ] T016 [P] [US1] Write offline integration test for mocked-HTTP ingestion, archive persistence, missing-market fallback, and upcoming probability serving in `tests/integration/test_us1_upcoming_flow.py`

### Implementation for User Story 1

- [ ] T017 [P] [US1] Implement FOMC calendar loader and target-range state updater (`FOMCMeeting`) in `src/fedy/ingest/calendar.py`
- [ ] T018 [P] [US1] Implement public prediction-market adapters over injected `httpx.BaseTransport` and deterministic `{cut, hold, raise}` bracket normalizer (`MarketSnapshot`) in `src/fedy/ingest/markets.py`
- [ ] T019 [P] [US1] Implement public Treasury yield, inflation, and employment data adapters with vintage `published_at` tracking (`MacroObservation`) in `src/fedy/ingest/macro.py`
- [ ] T020 [US1] Implement strictly point-in-time macro feature builder (`published_at <= cutoff`, fold-local median imputation) in `src/fedy/modeling/features.py`
- [ ] T021 [US1] Implement fixed-seed NumPy bootstrap 95% confidence interval calculator for per-meeting probability estimates in `src/fedy/modeling/intervals.py`
- [ ] T022 [US1] Implement `scikit-learn` L2-regularized multinomial logistic model, logit-space market blending, and macro-only fallback producing `ProbabilityEstimate` in `src/fedy/modeling/estimator.py` (depends on T020, T021)
- [ ] T023 [US1] Implement `GET /v1/events`, `GET /v1/events/{meeting_id}`, `GET /v1/probabilities/current`, and `GET /v1/probabilities/{meeting_id}/history` routes in `src/fedy/api/routes_v1.py` matching [openapi-v1.yaml](./contracts/openapi-v1.yaml)
- [ ] T024 [US1] Wire `ingest` and `estimate` subcommands into `src/fedy/cli.py`

**Checkpoint**: User Story 1 (MVP) is complete and independently testable end-to-end.

---

## Phase 4: User Story 2 - Compare Historical Calibration of Model vs. Market (Priority: P2)

**Goal**: Execute expanding-window walk-forward rebuilds over historical FOMC meetings without look-ahead bias, score model vs. market using Brier score, clipped log score, and reliability bins with 95% CIs and `n < 30` small-sample honesty notices, and expose via `GET /v1/calibration`.

**Independent Test**: Run `fedy rebuild` against the offline gzipped archive fixture, confirm `<60s` execution on a single laptop CPU, verify identical outputs across repeated runs and future-poisoning resistance, and inspect `GET /v1/calibration`.

### Tests for User Story 2 ⚠️

- [ ] T025 [P] [US2] Write unit tests for multi-class Brier score (`[0, 2]`), clipped log score (`1e-6`), paired bootstrap 95% CIs, `statsmodels` Wilson bin CIs, and `n < 30` small-sample honesty notices in `tests/unit/test_scoring_and_cis.py`
- [ ] T026 [P] [US2] Write determinism unit tests verifying identical walk-forward outputs across repeated runs with fixed seeds in `tests/unit/test_determinism.py`
- [ ] T027 [P] [US2] Write offline full-rebuild integration test verifying archive replay, future-poisoning invariance, `<60s` runtime budget, and `/v1/calibration` response schema in `tests/integration/test_offline_rebuild.py`

### Implementation for User Story 2

- [ ] T028 [P] [US2] Implement Pydantic v2 calibration models in `src/fedy/models/calibration.py` enforcing [data-model.md](./data-model.md) constraints for `CalibrationRun.run_id`, `CalibrationRun.created_at`, `CalibrationRun.horizon_label`, `CalibrationRun.seed`, `CalibrationRun.sample_size`, `CalibrationRun.small_sample_threshold`, `CalibrationRun.small_sample_notice`, `CalibrationRun.epsilon_clip`, `CalibrationRun.model_brier`, `CalibrationRun.model_brier_ci_low`, `CalibrationRun.model_brier_ci_high`, `CalibrationRun.market_brier`, `CalibrationRun.market_brier_ci_low`, `CalibrationRun.market_brier_ci_high`, `CalibrationRun.brier_diff`, `CalibrationRun.brier_diff_ci_low`, `CalibrationRun.brier_diff_ci_high`, `CalibrationRun.model_log_score`, `CalibrationRun.model_log_ci_low`, `CalibrationRun.model_log_ci_high`, `CalibrationRun.market_log_score`, `CalibrationRun.market_log_ci_low`, `CalibrationRun.market_log_ci_high`, `CalibrationRun.log_diff`, `CalibrationRun.log_diff_ci_low`, `CalibrationRun.log_diff_ci_high`, `CalibrationRun.rebuild_duration_ms`, `CalibrationRun.is_latest`; `CalibrationMeetingScore.run_id`, `CalibrationMeetingScore.meeting_id`, `CalibrationMeetingScore.cutoff_timestamp`, `CalibrationMeetingScore.realized_outcome`, `CalibrationMeetingScore.model_p_cut`, `CalibrationMeetingScore.model_p_hold`, `CalibrationMeetingScore.model_p_raise`, `CalibrationMeetingScore.market_p_cut`, `CalibrationMeetingScore.market_p_hold`, `CalibrationMeetingScore.market_p_raise`, `CalibrationMeetingScore.model_brier`, `CalibrationMeetingScore.market_brier`, `CalibrationMeetingScore.model_log_score`, `CalibrationMeetingScore.market_log_score`; and `CalibrationBin.run_id`, `CalibrationBin.forecaster`, `CalibrationBin.bin_index`, `CalibrationBin.bin_label`, `CalibrationBin.count`, `CalibrationBin.mean_predicted`, `CalibrationBin.observed_frequency`, `CalibrationBin.ci_low`, `CalibrationBin.ci_high`
- [ ] T029 [P] [US2] Implement multi-class Brier score, clipped log score, and 5-bin calibration reliability table with Wilson 95% CIs (`statsmodels.stats.proportion.proportion_confint`) in `src/fedy/modeling/scoring.py`
- [ ] T030 [US2] Extend `src/fedy/modeling/intervals.py` with fixed-seed NumPy paired bootstrap 95% CIs for Brier score, log score, and `model - market` score differences
- [ ] T031 [US2] Implement expanding-window walk-forward rebuild orchestrator with strict `T_j < cutoff` training isolation and `n < 30` honesty notice generation in `src/fedy/modeling/walk_forward.py` (depends on T020, T022, T029, T030)
- [ ] T032 [US2] Add `calibration_runs`, `calibration_meeting_scores`, and `calibration_bins` persistence and latest-horizon read queries to `src/fedy/storage/repository.py`
- [ ] T033 [US2] Implement `GET /v1/calibration` route in `src/fedy/api/routes_v1.py` and extend `tests/contract/test_api_v1_contract.py` for `/v1/calibration`
- [ ] T034 [US2] Wire `rebuild` subcommand into `src/fedy/cli.py`

**Checkpoint**: User Stories 1 and 2 are both independently functional and offline-verified.

---

## Phase 5: User Story 3 - Receive and Inspect Sharp-Move Market Alerts (Priority: P3)

**Goal**: Detect sharp market-implied probability shifts (`>= 10` percentage points in 24h) with 6h per-`(meeting_id, outcome)` cooldown deduplication, dispatch `HMAC-SHA256` signed webhook POSTs when configured via runtime env, and expose sanitized alert history on `GET /v1/alerts`.

**Independent Test**: Feed sequential market snapshots crossing the sharp-move threshold into mocked `httpx` transport, verify exact `X-Fedy-Signature` verification, confirm cooldown deduplication, and query `GET /v1/alerts` with zero secret exposure.

### Tests for User Story 3 ⚠️

- [ ] T035 [P] [US3] Write webhook contract tests verifying `WebhookAlertPayload` canonical JSON and `X-Fedy-Signature: sha256=...` over `"{timestamp}.{body}"` in `tests/contract/test_webhook_contract.py` per [webhook-alert-v1.md](./contracts/webhook-alert-v1.md)
- [ ] T036 [P] [US3] Write integration tests for sharp-move threshold detection, 6h cooldown deduplication, bounded retry on mocked 5xx webhook responses, unconfigured skip status, and `GET /v1/alerts` secret-hygiene in `tests/integration/test_alerts_and_hmac.py`

### Implementation for User Story 3

- [ ] T037 [P] [US3] Implement Pydantic v2 `SharpMoveAlert` and `WebhookAlertPayload` models in `src/fedy/models/alerts.py` enforcing [data-model.md](./data-model.md) constraints for `SharpMoveAlert.alert_id`, `SharpMoveAlert.meeting_id`, `SharpMoveAlert.outcome`, `SharpMoveAlert.prior_snapshot_id`, `SharpMoveAlert.current_snapshot_id`, `SharpMoveAlert.prior_probability`, `SharpMoveAlert.current_probability`, `SharpMoveAlert.delta`, `SharpMoveAlert.threshold_pp`, `SharpMoveAlert.lookback_hours`, `SharpMoveAlert.detected_at`, `SharpMoveAlert.delivery_status`, `SharpMoveAlert.http_status`, `SharpMoveAlert.delivery_attempts` and [webhook-alert-v1.md](./contracts/webhook-alert-v1.md)
- [ ] T038 [US3] Implement deterministic sharp-move rule evaluator (earliest baseline within `lookback_hours`) and `(meeting_id, outcome)` cooldown deduplication in `src/fedy/alerts/rules.py`
- [ ] T039 [US3] Implement `HMAC-SHA256` payload signer and bounded-retry `httpx` webhook dispatcher in `src/fedy/alerts/webhook.py` reading `FEDY_WEBHOOK_URL` and `FEDY_WEBHOOK_HMAC_SECRET` strictly from runtime config
- [ ] T040 [US3] Add `alert_events` persistence, cooldown lookup, and sanitized read queries to `src/fedy/storage/repository.py`
- [ ] T041 [US3] Implement `GET /v1/alerts` route in `src/fedy/api/routes_v1.py` and extend `tests/contract/test_api_v1_contract.py` for `/v1/alerts`
- [ ] T042 [US3] Wire `evaluate-alerts` subcommand and post-ingest alert hook into `src/fedy/cli.py`

**Checkpoint**: User Stories 1, 2, and 3 are all independently functional.

---

## Phase 6: User Story 4 - Browse Zero-Backend Static Dashboard (Priority: P4)

**Goal**: Build a zero-backend static Jinja2 + locally vendored Chart.js dashboard displaying per-meeting probability charts, market-vs-model comparisons, calibration reliability plots, 95% CIs, small-sample honesty notices, and recent alerts.

**Independent Test**: Run `fedy build-dashboard`, verify static output files exist with zero external CDN dependencies, and validate rendered HTML/snapshot JSON contains all probabilities, 95% CIs, calibration plots, honesty notices, and neutral non-trading disclaimers.

### Tests for User Story 4 ⚠️

- [ ] T043 [P] [US4] Write integration test verifying static Jinja2 dashboard generation, local `chart.umd.min.js` asset copy, zero external CDN URLs, 95% CI & small-sample honesty notice rendering, and snapshot JSON parity in `tests/integration/test_dashboard_build.py`

### Implementation for User Story 4

- [ ] T044 [P] [US4] Vendor offline Chart.js UMD bundle into `src/fedy/dashboard/static/chart.umd.min.js` and create dashboard stylesheet (including prominent small-sample honesty banner) in `src/fedy/dashboard/static/styles.css`
- [ ] T045 [P] [US4] Implement client-side Chart.js rendering logic for per-meeting probability bar charts with 95% CI error bars, market-vs-model history comparisons, and calibration reliability plot in `src/fedy/dashboard/static/dashboard.js`
- [ ] T046 [US4] Create Jinja2 static dashboard template in `src/fedy/dashboard/templates/index.html.j2` displaying upcoming probabilities, calibration table/plot, `n < 30` honesty notice, alert feed, and neutral non-trading disclaimer
- [ ] T047 [US4] Implement static dashboard builder exporting `index.html`, static assets, and `data/snapshot.json` from SQLite WAL in `src/fedy/dashboard/builder.py`
- [ ] T048 [US4] Wire `build-dashboard` subcommand into `src/fedy/cli.py` and optionally serve built static assets at `/` in `src/fedy/api/app.py`

**Checkpoint**: All four user stories are independently built and tested.

---

## Phase 7: Polish & Cross-Cutting Concerns

**Purpose**: Final documentation alignment, strict static-analysis verification, and end-to-end validation against `quickstart.md` and `constitution.md`.

- [ ] T049 [P] Clarify earliest-snapshot baseline rule in `specs/001-fomc-rate-probabilities/contracts/webhook-alert-v1.md` (resolving `CHK006` from `checklists/review.md`) and document usage/env configuration in `README.md`
- [ ] T050 Run full static quality gates (`ruff check src tests`, `ruff format --check src tests`, `mypy --strict src tests`) and fix any diagnostics
- [ ] T051 Run full offline `pytest` suite and execute `specs/001-fomc-rate-probabilities/quickstart.md` validation (verifying `<100ms` p95 `/v1/` API latency, `<60s` full walk-forward rebuild, and zero committed secrets)

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — starts immediately.
- **Foundational (Phase 2)**: Depends on Phase 1 — **BLOCKS** all user stories (`US1`–`US4`).
- **User Story 1 (Phase 3 - P1)**: Depends on Phase 2 — MVP core pipeline & `/v1/` meeting probability API.
- **User Story 2 (Phase 4 - P2)**: Depends on Phase 2 and reuses US1 point-in-time ingestion/features/estimator (`T017`–`T022`).
- **User Story 3 (Phase 5 - P3)**: Depends on Phase 2 and consumes US1 `MarketSnapshot` ingestion (`T018`); independent of US2.
- **User Story 4 (Phase 6 - P4)**: Depends on Phase 2 and reads SQLite outputs produced by US1, US2, and US3 (can be built in parallel against fixtures/repository interfaces).
- **Polish (Phase 7)**: Depends on all desired user stories being complete.

### Within Each User Story

- Write tests first and confirm initial failure before implementing production code.
- Pydantic models -> core domain/statistical services -> repository queries -> FastAPI `/v1/` routes -> CLI wiring.

### Parallel Opportunities

- **Phase 1**: `T003` and `T004` run in parallel after `T001`/`T002`.
- **Phase 2**: `T007`, `T008`, `T009` run in parallel once `T005`/`T006` establish config & schema.
- **Phase 3 (US1)**: `T013`–`T016` tests run in parallel; `T017`, `T018`, `T019` adapters run in parallel.
- **Phase 4 (US2)**: `T025`–`T027` tests run in parallel; `T028`, `T029` run in parallel.
- **Phase 5 (US3)**: `T035`–`T036` tests run in parallel; US3 can run concurrently with US2 after US1 ingestion (`T018`) is ready.
- **Phase 6 (US4)**: `T044` and `T045` static assets can be authored in parallel with `T043` tests.

### Parallel Example: User Story 1

```bash
# Run US1 test authoring in parallel:
Task: "T013 [P] [US1] Write unit tests for bracket mapping in tests/unit/test_bracket_mapping.py"
Task: "T014 [P] [US1] Write synthetic future-leak unit tests in tests/unit/test_future_leak.py"
Task: "T015 [P] [US1] Write /v1/ API contract tests in tests/contract/test_api_v1_contract.py"
Task: "T016 [P] [US1] Write offline US1 integration test in tests/integration/test_us1_upcoming_flow.py"

# Implement independent US1 public data adapters in parallel:
Task: "T017 [P] [US1] Implement FOMC calendar loader in src/fedy/ingest/calendar.py"
Task: "T018 [P] [US1] Implement market adapters & bracket normalizer in src/fedy/ingest/markets.py"
Task: "T019 [P] [US1] Implement macro adapters with PiT published_at in src/fedy/ingest/macro.py"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete **Phase 1: Setup** (`T001`–`T004`).
2. Complete **Phase 2: Foundational** (`T005`–`T012`).
3. Complete **Phase 3: User Story 1** (`T013`–`T024`).
4. **STOP and VALIDATE**: Run `pytest`, `ruff`, `mypy --strict`, and query `/v1/probabilities/current` to validate the MVP independently.

### Incremental Delivery

1. Setup + Foundational -> Core WAL storage, `.json.gz` archive, and read-only FastAPI skeleton ready.
2. Add **US1 (P1)** -> Upcoming meeting probabilities + 95% CIs served via `/v1/` (MVP!).
3. Add **US2 (P2)** -> Historical walk-forward calibration, Brier/log scoring, and `n < 30` small-sample honesty notices.
4. Add **US3 (P3)** -> Sharp-move market alert rules, cooldown dedupe, and HMAC-signed webhooks.
5. Add **US4 (P4)** -> Zero-backend static Jinja2 + Chart.js dashboard.
6. Run **Phase 7: Polish** -> Full static gates, offline CI, and `<100ms` / `<60s` performance validation.
