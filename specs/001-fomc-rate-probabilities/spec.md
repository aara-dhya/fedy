# Feature Specification: FOMC Rate Decision Probabilities & Calibration

**Feature Branch**: `001-fomc-rate-probabilities`

**Created**: 2026-12-21

**Status**: Draft

**Input**: User description: "build a project that estimates the probability that the US Federal Reserve will cut, hold or raise interest rates at each of its upcoming meetings. It collects the probabilities implied by prices on public prediction markets and combines them with free economic data, such as Treasury yields and inflation and employment figures, to build its own statistical estimate. It then compares that estimate with the market's using standard scoring methods, to measure how well calibrated each one is on past meetings. The results are available through an API, which can also send an alert when the market's probability moves sharply. It only reads public data. It doesn't trade, and it doesn't claim to predict the Fed better than the market does."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - View Upcoming Meeting Rate Probabilities (Priority: P1)

An analyst or automated consumer queries the read-only API to retrieve the latest probabilities
that the US Federal Reserve (FOMC) will cut, hold, or raise its policy target rate at each
scheduled upcoming meeting, showing both the public prediction-market implied probabilities and the
system's statistical estimate side by side with uncertainty bounds.

**Why this priority**: Delivering transparent, well-normalized cut/hold/raise probabilities for
upcoming FOMC meetings from both public prediction markets and macroeconomic signals is the core
purpose of the system.

**Independent Test**: Can be fully tested by ingesting recorded public prediction-market quotes and
public macroeconomic series for scheduled upcoming meetings, generating estimates, and querying the
read-only upcoming-meetings endpoint to confirm valid, normalized probabilities with 95% confidence
intervals.

**Acceptance Scenarios**:

1. **Given** public prediction-market prices and recent Treasury yield, inflation, and employment
   series are loaded, **When** a consumer requests probabilities for upcoming scheduled FOMC
   meetings, **Then** the system returns each meeting's identifier, meeting date, market-implied
   probabilities (`cut`, `hold`, `raise`), and statistical model probabilities (`cut`, `hold`,
   `raise`) summing to 1.0 within rounding tolerance, along with 95% confidence intervals and data
   freshness timestamps.
2. **Given** a scheduled meeting has no active prediction-market contract yet or a market source is
   temporarily unavailable, **When** a consumer requests upcoming meeting probabilities, **Then** the
   system still serves the statistical estimate with an explicit status indicator noting the missing
   or stale market input rather than fabricating market odds.
3. **Given** any consumer interacts with the service, **When** inspecting available capabilities and
   responses, **Then** no trading, order-execution, or brokerage functionality exists, and outputs
   present neutral comparisons without claiming superiority over market prices.

---

### User Story 2 - Compare Historical Calibration of Model vs. Market (Priority: P2)

A researcher or user evaluates how well calibrated the statistical model and the prediction market
have been across past FOMC meetings using walk-forward out-of-sample scoring (Brier score, log
score, and calibration diagnostics) without look-ahead bias, complete with 95% confidence intervals
and small-sample honesty notices.

**Why this priority**: Measuring calibration rigorously on historical meetings validates whether the
statistical estimate is coherent and ensures intellectual honesty when comparing against market-implied
probabilities.

**Independent Test**: Can be fully tested by running a full walk-forward rebuild over historical
FOMC meetings with recorded point-in-time market and economic releases, verifying that no future
observations leak into prior forecasts, and querying the historical calibration endpoint.

**Acceptance Scenarios**:

1. **Given** historical FOMC meeting outcomes, point-in-time prediction-market snapshots, and
   vintage-dated macroeconomic series, **When** a full walk-forward rebuild executes, **Then** each
   past meeting's forecast is produced using strictly information available prior to that meeting's
   cut-off timestamp and completes within 60 seconds on a single standard laptop processor.
2. **Given** completed historical walk-forward evaluations, **When** a user requests calibration
   results via the read-only API, **Then** the response reports multi-class Brier scores, log scores,
   and outcome-bucket reliability metrics for both the model and the market, accompanied by 95%
   confidence intervals.
3. **Given** the number of evaluated historical meetings falls below the reliability threshold (e.g.,
   fewer than 30 meetings), **When** calibration metrics are returned, **Then** the response includes
   an explicit small-sample honesty notice explaining that statistical power is limited and score
   differences may reflect sampling noise.

---

### User Story 3 - Receive and Inspect Sharp-Move Market Alerts (Priority: P3)

An operator or downstream subscriber configures a sharp-move threshold and receives an automated
alert when the market-implied probability for `cut`, `hold`, or `raise` at an upcoming FOMC meeting
changes abruptly, while consumers can also inspect recent alert events through the read-only API.

**Why this priority**: Timely awareness of sudden repricing in FOMC expectations adds operational
monitoring value once probability ingestion and tracking are in place.

**Independent Test**: Can be fully tested by feeding sequential prediction-market snapshots where a
meeting's implied `cut` probability jumps beyond the configured threshold within the lookback
window, verifying outbound alert dispatch and inspecting the recorded alert via the read-only alerts
endpoint.

**Acceptance Scenarios**:

1. **Given** a configured probability-move threshold (e.g., absolute change >= 10 percentage points)
   and lookback window (e.g., 24 hours), **When** a newly collected market snapshot shows a change
   meeting or exceeding the threshold for any outcome (`cut`, `hold`, `raise`) of an upcoming meeting,
   **Then** the system emits an alert containing the meeting date, affected outcome, prior and current
   probabilities, delta, and observation timestamps.
2. **Given** repeated polling cycles occur while the same move remains in the lookback window,
   **When** no new incremental jump occurs, **Then** cooldown/deduplication rules prevent duplicate
   alerts for the same move event.
3. **Given** alerts have been triggered, **When** a consumer queries the read-only alerts endpoint,
   **Then** the system returns the chronological alert history within 100 ms at the 95th percentile
   without exposing any secrets or webhook credentials.

---

### User Story 4 - Browse Zero-Backend Static Dashboard (Priority: P4)

A non-technical stakeholder opens a standalone static web dashboard in a browser to inspect
upcoming FOMC meeting probabilities, historical model-vs-market calibration scores, 95% confidence
intervals, small-sample honesty notices, and recent sharp-move alerts without running a separate
interactive frontend backend.

**Why this priority**: A self-contained static dashboard makes the estimates, uncertainty bounds,
and honesty disclaimers accessible to human readers alongside the programmatic API.

**Independent Test**: Can be fully tested by opening the generated static dashboard assets against
the read-only API (or static snapshot artifacts) and verifying that all probabilities, 95% CIs,
calibration comparisons, and small-sample notices render clearly with no server-side session state.

**Acceptance Scenarios**:

1. **Given** the static dashboard is opened by a user, **When** data is loaded from the read-only
   API or precomputed static data snapshots, **Then** upcoming meetings display market vs.
   statistical `cut`/`hold`/`raise` probabilities and 95% confidence intervals side by side.
2. **Given** historical calibration data has a limited sample size, **When** the calibration section
   renders, **Then** the dashboard prominently displays the 95% CIs and the small-sample honesty
   notice alongside Brier and log scores.

---

### Edge Cases

- **Missing or delayed economic releases**: What happens when an expected inflation, employment, or
  Treasury yield series is delayed or temporarily unreachable? The system uses the latest
  previously published observation prior to the evaluation timestamp, marks the series freshness
  status, and does not crash or extrapolate future values.
- **Unusual or unscheduled inter-meeting policy moves**: What happens if the Federal Reserve holds an
  emergency unscheduled meeting? Scheduled meetings remain anchored to the published FOMC calendar,
  and historical records explicitly distinguish scheduled vs. unscheduled policy events so calibration
  comparisons remain apples-to-apples.
- **Extreme or near-zero probabilities in log score**: What happens when an observed outcome had a
  0.0 or 1.0 market/model probability? Probability estimates are bounded with documented numerical
  epsilon clipping prior to log-score calculation to avoid undefined infinite scores, and clipping
  rules are applied identically to both model and market.
- **Incomplete or illiquid prediction-market brackets**: What happens when prediction-market
  contracts represent granular target-rate ranges (e.g., -50 bps, -25 bps, 0 bps, +25 bps) or omit
  an extreme tail? Granular rate-change brackets are deterministically mapped and aggregated into
  `cut`, `hold`, and `raise` relative to the current FOMC target range, normalized cleanly, and
  flagged if total market bid/ask liquidity or coverage is incomplete.
- **Revisions to macroeconomic data (vintage vs. revised)**: What happens when historical inflation
  or employment numbers are revised months later? Walk-forward evaluation MUST respect publication
  release dates (point-in-time availability) and never feed post-meeting revisions into pre-meeting
  historical estimates.
- **Alert channel failure**: What happens when an outbound alert webhook fails or times out? The
  alert event is still recorded in the read-only alert log with delivery status, and the failure
  does not halt probability ingestion or API serving.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST maintain a calendar of upcoming and historical scheduled US Federal
  Reserve (FOMC) policy meetings along with the prevailing federal funds target rate range prior to
  each meeting.
- **FR-002**: System MUST collect public prediction-market prices for upcoming FOMC meetings using
  only publicly accessible data sources requiring no private trading accounts or committed secrets,
  and map contract prices into normalized probabilities for `cut`, `hold`, and `raise`.
- **FR-003**: System MUST collect free public macroeconomic indicators—including US Treasury yields,
  inflation metrics, and employment figures—with explicit observation and publication timestamps.
- **FR-004**: System MUST combine market-implied probabilities and macroeconomic indicators into an
  independent statistical probability distribution over `{cut, hold, raise}` for each upcoming
  meeting, ensuring probabilities are non-negative and sum to 1.0.
- **FR-005**: System MUST execute reproducible walk-forward historical evaluations across past FOMC
  meetings using strictly point-in-time data available prior to each meeting's decision timestamp
  (zero future-information leakage).
- **FR-006**: System MUST compare the statistical estimate against market-implied probabilities on
  past meetings using multi-class Brier score, log score, and calibration reliability summaries.
- **FR-007**: System MUST compute and attach 95% confidence intervals (CIs) to reported probability
  and calibration metrics, and MUST attach an explicit small-sample honesty notice whenever the
  evaluated meeting count is below the configured statistical reliability threshold.
- **FR-008**: System MUST expose all upcoming meeting probabilities, historical calibration
  comparisons, data-freshness metadata, and alert history through a read-only versioned HTTP API
  (`/v1/`).
- **FR-009**: System MUST detect sharp moves in market-implied probabilities exceeding a configurable
  percentage-point threshold within a configurable lookback window, record the alert event, and
  dispatch outbound alert notifications (when configured via runtime environment) with cooldown
  deduplication.
- **FR-010**: System MUST provide a zero-backend static dashboard displaying upcoming meeting
  probabilities, model-vs-market calibration scores, 95% confidence intervals, small-sample honesty
  notices, and recent sharp-move alerts.
- **FR-011**: System MUST NOT execute trades, manage brokerage positions, accept user orders, or
  present marketing claims that it outperforms the market.
- **FR-012**: System MUST produce deterministic outputs when given identical historical inputs,
  snapshots, and seeds, and support completely offline test execution with mocked external sources.

### Key Entities *(include if feature involves data)*

- **FOMCMeeting**: Represents a scheduled Federal Reserve policy meeting; attributes include meeting
  identifier, meeting date, status (`upcoming` or `completed`), prior target rate range, and realized
  decision outcome (`cut`, `hold`, `raise`, or `pending`).
- **MarketSnapshot**: Represents point-in-time public prediction-market implied probabilities for a
  specific `FOMCMeeting`; attributes include source identifier, capture timestamp, raw contract
  implied odds, normalized `{cut, hold, raise}` probabilities, and quality/freshness flags.
- **MacroObservation**: Represents a public economic data point (Treasury yield, inflation, or
  employment indicator); attributes include series identifier, reference period, observation value,
  and publication release timestamp.
- **ProbabilityEstimate**: Represents the system's combined statistical estimate for an `FOMCMeeting`
  at an evaluation timestamp; attributes include `{cut, hold, raise}` point probabilities, 95%
  confidence intervals, input snapshot references, and model version metadata.
- **CalibrationReport**: Represents walk-forward historical evaluation comparing model and market
  forecasts across completed meetings; attributes include sample size (`n`), Brier scores, log scores,
  calibration buckets, 95% confidence intervals, and small-sample honesty notice text.
- **SharpMoveAlert**: Represents a detected abrupt shift in market-implied probability for an
  upcoming `FOMCMeeting`; attributes include alert identifier, meeting reference, outcome
  (`cut`, `hold`, or `raise`), prior and current probabilities, delta, lookback window, detection
  timestamp, and notification delivery status.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Consumers querying read-only `/v1/` endpoints receive upcoming meeting probabilities,
  calibration reports, or alert histories in under 100 milliseconds at the 95th percentile on a
  single standard laptop processor.
- **SC-002**: A full end-to-end walk-forward historical rebuild and calibration scoring run completes
  in under 60 seconds on a single standard laptop processor.
- **SC-003**: 100% of historical walk-forward forecasts pass automated synthetic future-leakage
  verification, confirming zero dependence on post-cutoff economic releases or post-meeting market
  prices.
- **SC-004**: 100% of reported calibration comparisons display 95% confidence intervals and trigger
  an explicit small-sample honesty notice whenever evaluated historical meetings are fewer than 30.
- **SC-005**: Repeated evaluation runs over identical snapshots and economic inputs produce
  reproducible probability estimates and calibration scores with zero nondeterministic drift.
- **SC-006**: 100% of simulated sharp market probability moves exceeding the configured threshold
  generate exactly one alert event per move window and dispatch notifications when an outbound alert
  target is configured.

## Assumptions

- **Target Rate Outcomes**: Policy decisions are categorized into three mutually exclusive outcomes—
  `cut` (target range lowered), `hold` (target range unchanged), and `raise` (target range
  increased)—regardless of step size (e.g., 25 bps vs. 50 bps cuts both map to `cut`).
- **Public Data Sources**: Prediction-market data comes from publicly readable market endpoints
  (e.g., public event-contract exchanges) and macroeconomic data comes from free public releases
  (e.g., US Treasury and federal statistical series such as FRED/BLS/Treasury feeds) without paid
  licenses or private credentials.
- **Alert Delivery**: Sharp-move alerts are recorded in the read-only `/v1/` alert feed by default
  and optionally pushed to a user-configured webhook URL supplied at runtime via environment
  configuration (never committed to the repository). Default alert sensitivity is an absolute move
  of `>= 10` percentage points within a 24-hour lookback window with a 6-hour per-meeting-outcome
  cooldown, all configurable.
- **Small-Sample Threshold**: A default threshold of `n < 30` historical meetings triggers the
  explicit small-sample honesty notice, reflecting standard statistical caution on finite FOMC
  meeting histories (~8 scheduled meetings per year).
- **No Authentication for Read-Only API**: Because all inputs and outputs are derived exclusively
  from public data and non-transactional estimates, the `/v1/` read-only API does not require user
  accounts or login flows in v1.
