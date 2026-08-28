from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    bot_token: str
    admin_tg_ids: str
    xui_base_url: str
    xui_api_token: str
    xui_inbound_id: int
    xui_verify_tls: bool = True
    trial_days: int = 30
    trial_total_gb: int = 100
    trial_limit_ip: int = 3
    database_path: Path = Path("data/vpn_bot.db")

    @field_validator("bot_token", "xui_api_token")
    @classmethod
    def secret_must_not_be_empty(cls, value: str) -> str:
        if not value.strip() or value.startswith("replace-"):
            raise ValueError("secret is missing")
        return value.strip()

    @field_validator("xui_base_url")
    @classmethod
    def normalize_base_url(cls, value: str) -> str:
        value = value.strip().rstrip("/")
        if not value.startswith(("http://", "https://")):
            raise ValueError("XUI_BASE_URL must start with http:// or https://")
        return value

    @field_validator("xui_inbound_id", "trial_days", "trial_total_gb", "trial_limit_ip")
    @classmethod
    def must_be_positive(cls, value: int) -> int:
        if value <= 0:
            raise ValueError("value must be positive")
        return value

    @property
    def admin_ids(self) -> frozenset[int]:
        try:
            ids = frozenset(
                int(item.strip())
                for item in self.admin_tg_ids.split(",")
                if item.strip()
            )
        except ValueError as exc:
            raise ValueError("ADMIN_TG_IDS must contain comma-separated integers") from exc
        if not ids:
            raise ValueError("ADMIN_TG_IDS must contain at least one ID")
        return ids

    @property
    def trial_total_bytes(self) -> int:
        return self.trial_total_gb * 1024**3
