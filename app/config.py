from __future__ import annotations

from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    bot_token: str
    admin_user_ids: list[int] = Field(default_factory=list)
    group_chat_id: int

    public_base_url: str = ""
    tribute_webhook_secret: str = ""
    tribute_webhook_path: str = "/tribute/webhook"

    web_host: str = "0.0.0.0"
    web_port: int = 8080

    database_url: str = "sqlite+aiosqlite:///./data/donate.db"
    default_currency: str = "RUB"

    @field_validator("admin_user_ids", mode="before")
    @classmethod
    def _split_admins(cls, v: object) -> object:
        if v is None or v == "":
            return []
        if isinstance(v, str):
            return [int(x) for x in v.replace(";", ",").split(",") if x.strip()]
        if isinstance(v, int):
            return [v]
        return v


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
