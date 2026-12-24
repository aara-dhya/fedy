<!--
Sync Impact Report
- Version change: template (unratified) -> 1.0.0
- Modified principles:
  - Template Principle 1 -> I. Strict Code Quality & Zero Committed Secrets
  - Template Principle 2 -> II. Offline-First & Deterministic Testing (NON-NEGOTIABLE)
  - Template Principle 3 -> III. Transparent Read-Only UX & Statistical Honesty
  - Template Principle 4 -> IV. Single-Laptop Performance Budgets
  - Template Principle 5 -> Removed (consolidated into 4 core principles matching project mandate)
- Added sections:
  - Technical & Security Constraints
  - Development Workflow & Quality Gates
- Removed sections:
  - None (replaced template placeholders)
- Follow-up TODOs:
  - None
-->

# fedy Constitution

## Core Principles

### I. Strict Code Quality & Zero Committed Secrets

All Python source and test code MUST target Python 3.11+ and pass `ruff` linting/formatting and
`mypy --strict` type checking with zero errors. All external inputs, configuration payloads, and
serialized API boundaries MUST be validated through Pydantic v2 models before crossing into core
domain logic. Secrets, API keys, tokens, and credentials MUST NEVER be committed to version control;
sensitive configuration MUST be injected exclusively via runtime environment or untracked local files.

*Rationale*: Strict static typing and schema validation catch boundary regressions before runtime,
while zero-secret discipline prevents irreversible credential exposure in repository history.

### II. Offline-First & Deterministic Testing (NON-NEGOTIABLE)

Continuous integration and local test suites MUST run via `pytest` completely offline, with zero
live network dependencies. Every feature and pipeline change MUST be covered by:
- **Synthetic future-leak tests** verifying that walk-forward and evaluation pipelines cannot read
  information beyond each prediction timestamp.
- **Determinism tests** verifying bit-for-bit or tolerance-exact reproducibility across repeated runs
  given fixed seeds and inputs.
- **Mocked-HTTP and API contract tests** validating external data-fetcher adapters against recorded
  or synthetic payloads and verifying `/v1/` response schemas against Pydantic v2 contracts.

*Rationale*: Offline execution keeps CI fast and hermetic, while anti-leak and determinism checks
protect walk-forward validity against silent temporal contamination or nondeterministic drift.

### III. Transparent Read-Only UX & Statistical Honesty

The service surface MUST expose a transparent, read-only `/v1/` HTTP API alongside a zero-backend
static dashboard (requiring no server-side session state or separate application backend). Every
reported metric, estimate, or evaluation summary surfaced by the API and dashboard MUST display
95% confidence intervals (CIs) and explicit small-sample honesty notices whenever sample counts fall
below statistically reliable thresholds.

*Rationale*: Read-only endpoints minimize operational attack surface, a static dashboard ensures
portable inspection, and explicit uncertainty bounds prevent over-interpreting noisy small samples.

### IV. Single-Laptop Performance Budgets

System execution MUST meet two hard latency and throughput budgets on a single standard laptop CPU:
- Read-only `/v1/` API endpoints MUST achieve `<100ms` p95 response latency under expected local
  query workloads.
- A full walk-forward rebuild MUST complete in `<60s` end-to-end on a single laptop CPU without
  requiring distributed compute, GPUs, or remote clusters.

*Rationale*: Enforcing laptop-scale compute budgets keeps iteration loops immediate, makes full
rebuilds auditable by any contributor, and avoids hidden infrastructure dependencies.

## Technical & Security Constraints

- **Runtime & Language**: Python 3.11+ is mandatory across all packages, scripts, and CI runners.
- **Static Analysis**: `ruff` (lint + format) and `mypy --strict` MUST be configured at repository
  root and enforced with zero unchecked exemptions unless justified inline with a specific error code.
- **Boundary Models**: Pydantic v2 models MUST define all `/v1/` API payloads, external ingestion
  schemas, and persisted artifact contracts.
- **API & Dashboard Separation**: `/v1/` routes MUST remain strictly read-only (`GET`/`HEAD` semantics);
  the static dashboard MUST consume `/v1/` JSON or static build artifacts directly without requiring
  a stateful frontend backend.
- **Secret Hygiene**: `.gitignore` and pre-commit/CI checks MUST block credential files, `.env`
  secrets, and hardcoded tokens from entering commits.

## Development Workflow & Quality Gates

Every pull request or change set MUST satisfy all quality gates prior to merge:
1. `ruff` check and format verification pass cleanly.
2. `mypy --strict` passes across source and tests.
3. Offline `pytest` suite passes with no network access, including synthetic future-leak,
   determinism, mocked-HTTP, and `/v1/` contract suites.
4. UI/API outputs verified to include 95% CIs and small-sample honesty notices where applicable.
5. Changes affecting walk-forward computation or `/v1/` read paths MUST include benchmark evidence
   confirming `<60s` full rebuild and `<100ms` p95 API read latency on a single laptop CPU.

## Governance

This constitution supersedes all other engineering practices and conventions in the repository.
- **Amendment Procedure**: Proposed amendments MUST be documented with rationale, impact assessment
  on existing specs/plans/tasks, and explicit version bump classification before ratification.
- **Versioning Policy**: Semantic versioning (`MAJOR.MINOR.PATCH`) applies to this document:
  - `MAJOR`: Backward-incompatible principle removals, relaxations, or redefinitions.
  - `MINOR`: New principle or section additions, or materially expanded mandatory guidance.
  - `PATCH`: Clarifications, wording improvements, or non-semantic formatting refinements.
- **Compliance Review**: All specifications, implementation plans, task lists, and code reviews MUST
  verify explicit alignment with Principles I–IV; any temporary exception MUST be documented with
  remediation scope and expiration criteria.

**Version**: 1.0.0 | **Ratified**: 2026-12-21 | **Last Amended**: 2026-12-21
