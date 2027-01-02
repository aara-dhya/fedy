from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator, model_validator

MeetingStatus = Literal["upcoming", "completed"]
Outcome = Literal["cut", "hold", "raise"]
CoverageStatus = Literal["complete", "partial", "stale", "missing"]
MacroCategory = Literal["treasury_yield", "policy_rate", "inflation", "employment"]
FeatureFreshnessStatus = Literal["fresh", "partial_stale", "market_missing"]

_PROB_SUM_TOL = 1e-6


def _ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Timestamp must be timezone-aware (UTC ISO-8601)")
    return value.astimezone(UTC)


def _require_non_blank(value: str, field_name: str) -> str:
    stripped = value.strip()
    if not stripped:
        raise ValueError(f"{field_name} must be non-empty")
    return stripped


def _validate_prob_sum(p_cut: float, p_hold: float, p_raise: float, label: str) -> None:
    total = p_cut + p_hold + p_raise
    if abs(total - 1.0) > _PROB_SUM_TOL:
        raise ValueError(
            f"{label} probabilities must sum to 1.0 within {_PROB_SUM_TOL} (got {total:.8f})"
        )


class FOMCMeeting(BaseModel):
    """Scheduled or unscheduled US Federal Reserve policy meeting."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    meeting_id: str = Field(min_length=1)
    meeting_date: date
    decision_timestamp: datetime
    status: MeetingStatus
    is_scheduled: bool = True
    prior_lower_bps: int
    prior_upper_bps: int
    realized_lower_bps: int | None = None
    realized_upper_bps: int | None = None
    realized_outcome: Outcome | None = None

    @field_validator("meeting_id")
    @classmethod
    def _validate_meeting_id(cls, value: str) -> str:
        return _require_non_blank(value, "meeting_id")

    @field_validator("decision_timestamp")
    @classmethod
    def _validate_decision_timestamp(cls, value: datetime) -> datetime:
        return _ensure_utc(value)

    @model_validator(mode="after")
    def _validate_meeting_state(self) -> FOMCMeeting:
        if self.prior_lower_bps > self.prior_upper_bps:
            raise ValueError("prior_lower_bps must be <= prior_upper_bps")

        realized_fields = (
            self.realized_lower_bps,
            self.realized_upper_bps,
            self.realized_outcome,
        )
        if self.status == "upcoming":
            if any(field is not None for field in realized_fields):
                raise ValueError(
                    "upcoming meeting must have realized_lower_bps, realized_upper_bps, "
                    "and realized_outcome set to None"
                )
        else:
            if (
                self.realized_lower_bps is None
                or self.realized_upper_bps is None
                or self.realized_outcome is None
            ):
                raise ValueError(
                    "completed meeting must populate realized_lower_bps, realized_upper_bps, "
                    "and realized_outcome"
                )
            if self.realized_lower_bps > self.realized_upper_bps:
                raise ValueError("realized_lower_bps must be <= realized_upper_bps")

            prior_sum = self.prior_lower_bps + self.prior_upper_bps
            realized_sum = self.realized_lower_bps + self.realized_upper_bps
            expected_outcome: Outcome
            if realized_sum < prior_sum:
                expected_outcome = "cut"
            elif realized_sum > prior_sum:
                expected_outcome = "raise"
            else:
                expected_outcome = "hold"
            if self.realized_outcome != expected_outcome:
                raise ValueError(
                    f"realized_outcome '{self.realized_outcome}' does not match "
                    f"target-range change (expected '{expected_outcome}')"
                )
        return self


class MarketSnapshot(BaseModel):
    """Point-in-time prediction-market implied probabilities mapped to {cut, hold, raise}."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    snapshot_id: str = Field(min_length=1)
    meeting_id: str = Field(min_length=1)
    source: str = Field(min_length=1)
    captured_at: datetime
    p_cut: float = Field(ge=0.0, le=1.0, allow_inf_nan=False)
    p_hold: float = Field(ge=0.0, le=1.0, allow_inf_nan=False)
    p_raise: float = Field(ge=0.0, le=1.0, allow_inf_nan=False)
    raw_probability_sum: float = Field(ge=0.0, allow_inf_nan=False)
    coverage_status: CoverageStatus
    archive_batch_id: str | None = None

    @field_validator("snapshot_id", "meeting_id", "source")
    @classmethod
    def _validate_required_ids(cls, value: str, info: ValidationInfo) -> str:
        return _require_non_blank(value, info.field_name or "value")

    @field_validator("archive_batch_id")
    @classmethod
    def _validate_archive_batch_id(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _require_non_blank(value, "archive_batch_id")

    @field_validator("captured_at")
    @classmethod
    def _validate_captured_at(cls, value: datetime) -> datetime:
        return _ensure_utc(value)

    @model_validator(mode="after")
    def _validate_probabilities(self) -> MarketSnapshot:
        _validate_prob_sum(self.p_cut, self.p_hold, self.p_raise, "market snapshot")
        return self


class MacroObservation(BaseModel):
    """Point-in-time public macroeconomic indicator vintage observation."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    observation_id: str = Field(min_length=1)
    series_id: str = Field(min_length=1)
    category: MacroCategory
    reference_date: date
    published_at: datetime
    value: float = Field(allow_inf_nan=False)
    source: str = Field(min_length=1)
    archive_batch_id: str | None = None

    @field_validator("observation_id", "series_id", "source")
    @classmethod
    def _validate_required_ids(cls, value: str, info: ValidationInfo) -> str:
        return _require_non_blank(value, info.field_name or "value")

    @field_validator("archive_batch_id")
    @classmethod
    def _validate_archive_batch_id(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _require_non_blank(value, "archive_batch_id")

    @field_validator("published_at")
    @classmethod
    def _validate_published_at(cls, value: datetime) -> datetime:
        return _ensure_utc(value)


class ProbabilityEstimate(BaseModel):
    """Statistical model probability estimate with 95% CIs and macro-only component."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    estimate_id: str = Field(min_length=1)
    meeting_id: str = Field(min_length=1)
    as_of: datetime
    horizon_label: str = Field(min_length=1)
    p_cut: float = Field(ge=0.0, le=1.0, allow_inf_nan=False)
    p_hold: float = Field(ge=0.0, le=1.0, allow_inf_nan=False)
    p_raise: float = Field(ge=0.0, le=1.0, allow_inf_nan=False)
    ci_cut_low: float = Field(ge=0.0, le=1.0, allow_inf_nan=False)
    ci_cut_high: float = Field(ge=0.0, le=1.0, allow_inf_nan=False)
    ci_hold_low: float = Field(ge=0.0, le=1.0, allow_inf_nan=False)
    ci_hold_high: float = Field(ge=0.0, le=1.0, allow_inf_nan=False)
    ci_raise_low: float = Field(ge=0.0, le=1.0, allow_inf_nan=False)
    ci_raise_high: float = Field(ge=0.0, le=1.0, allow_inf_nan=False)
    macro_only_cut: float = Field(ge=0.0, le=1.0, allow_inf_nan=False)
    macro_only_hold: float = Field(ge=0.0, le=1.0, allow_inf_nan=False)
    macro_only_raise: float = Field(ge=0.0, le=1.0, allow_inf_nan=False)
    market_snapshot_id: str | None = None
    model_version: str = Field(min_length=1)
    feature_freshness_status: FeatureFreshnessStatus
    is_current: bool = False

    @field_validator("estimate_id", "meeting_id", "horizon_label", "model_version")
    @classmethod
    def _validate_required_ids(cls, value: str, info: ValidationInfo) -> str:
        return _require_non_blank(value, info.field_name or "value")

    @field_validator("market_snapshot_id")
    @classmethod
    def _validate_market_snapshot_id(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _require_non_blank(value, "market_snapshot_id")

    @field_validator("as_of")
    @classmethod
    def _validate_as_of(cls, value: datetime) -> datetime:
        return _ensure_utc(value)

    @model_validator(mode="after")
    def _validate_estimate_constraints(self) -> ProbabilityEstimate:
        _validate_prob_sum(self.p_cut, self.p_hold, self.p_raise, "estimate")
        _validate_prob_sum(
            self.macro_only_cut,
            self.macro_only_hold,
            self.macro_only_raise,
            "macro-only",
        )

        for label, low, prob, high in (
            ("cut", self.ci_cut_low, self.p_cut, self.ci_cut_high),
            ("hold", self.ci_hold_low, self.p_hold, self.ci_hold_high),
            ("raise", self.ci_raise_low, self.p_raise, self.ci_raise_high),
        ):
            if not (0.0 <= low <= prob <= high <= 1.0):
                raise ValueError(
                    f"CI bounds for '{label}' must satisfy 0.0 <= ci_low <= p <= ci_high <= 1.0 "
                    f"(got low={low}, p={prob}, high={high})"
                )

        if (
            self.feature_freshness_status == "market_missing"
            and self.market_snapshot_id is not None
        ):
            raise ValueError(
                "market_snapshot_id must be None when feature_freshness_status is 'market_missing'"
            )
        if self.feature_freshness_status == "fresh" and self.market_snapshot_id is None:
            raise ValueError(
                "market_snapshot_id must be set when feature_freshness_status is 'fresh'"
            )
        return self
