from pathlib import Path

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="FEDY_",
        extra="ignore",
        frozen=True,
    )

    db_path: Path = Path("data/fedy.sqlite")
    archive_dir: Path = Path("data/archive")
    dashboard_out_dir: Path = Path("dist")

    small_sample_threshold: int = Field(default=30, ge=1)
    default_horizon_label: str = "T-24h"
    random_seed: int = Field(default=42, ge=0)
    epsilon_clip: float = Field(default=1e-6, gt=0.0, lt=0.5)
    bootstrap_iterations: int = Field(default=2000, ge=100)
    market_blend_weight: float = Field(default=0.7, ge=0.0, le=1.0)

    # Sharp-move alert defaults
    alert_threshold_pp: float = Field(default=0.10, gt=0.0, le=1.0)
    alert_lookback_hours: int = Field(default=24, ge=1)
    alert_cooldown_hours: int = Field(default=6, ge=0)

    # Outbound webhook (env-only; never persisted to SQLite)
    webhook_url: SecretStr | None = None
    webhook_hmac_secret: SecretStr | None = None
    webhook_timeout_seconds: float = Field(default=5.0, gt=0.0, le=60.0)
    webhook_max_retries: int = Field(default=3, ge=1, le=10)

    @field_validator("webhook_url", "webhook_hmac_secret", mode="before")
    @classmethod
    def _empty_to_none(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("webhook_url")
    @classmethod
    def _validate_webhook_url(cls, value: SecretStr | None) -> SecretStr | None:
        if value is not None:
            raw = value.get_secret_value()
            if not raw.startswith(("https://", "http://")):
                raise ValueError("FEDY_WEBHOOK_URL must start with http:// or https://")
        return value

    @model_validator(mode="after")
    def _validate_webhook_pair(self) -> "Settings":
        if self.webhook_url is not None and self.webhook_hmac_secret is None:
            raise ValueError("FEDY_WEBHOOK_HMAC_SECRET is required when FEDY_WEBHOOK_URL is set")
        return self

    @property
    def webhook_enabled(self) -> bool:
        return self.webhook_url is not None and self.webhook_hmac_secret is not None


def get_settings() -> Settings:
    """Return a Settings instance populated from the current environment."""
    return Settings()

# Dec 28

# Happy New Year