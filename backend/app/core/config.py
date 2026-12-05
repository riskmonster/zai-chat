from functools import lru_cache
from pathlib import Path
from typing import Literal, Self

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_env: Literal["development", "test", "production"] = "development"
    database_url: str
    wx_app_id: str
    wx_app_secret: SecretStr = SecretStr("")
    wx_api_base_url: str = "https://api.weixin.qq.com"
    context7_api_key: SecretStr = SecretStr("")
    context7_mcp_url: str = "https://mcp.context7.com/mcp"
    context7_connect_timeout_seconds: float = Field(default=10.0, gt=0, le=30)
    context7_read_timeout_seconds: float = Field(default=20.0, gt=0, le=60)
    context7_write_timeout_seconds: float = Field(default=10.0, gt=0, le=30)
    context7_pool_timeout_seconds: float = Field(default=5.0, gt=0, le=30)
    context7_max_connections: int = Field(default=4, ge=1, le=20)
    context7_max_keepalive_connections: int = Field(default=2, ge=1, le=20)
    context7_max_concurrency: int = Field(default=2, ge=1, le=10)
    context7_max_retries: int = Field(default=2, ge=0, le=5)
    context7_retry_base_delay_seconds: float = Field(default=0.2, ge=0, le=5)
    context7_cache_ttl_seconds: int = Field(default=60, ge=0, le=3600)
    context7_max_answer_chars: int = Field(default=6000, ge=500, le=12000)
    jwt_secret: SecretStr
    jwt_issuer: str = "zai-wp-chat-api"
    jwt_audience: str = "zai-wp-chat-mini-program"
    access_token_ttl_seconds: int = Field(default=900, ge=60, le=86400)
    refresh_token_ttl_seconds: int = Field(default=2_592_000, ge=3600)
    request_timeout_seconds: float = Field(default=5.0, gt=0, le=30)
    privacy_version: str = Field(default="2026-11", min_length=1, max_length=32)

    @field_validator("jwt_secret")
    @classmethod
    def validate_jwt_secret(cls, value: SecretStr) -> SecretStr:
        secret = value.get_secret_value()
        if len(secret) < 32:
            raise ValueError("JWT_SECRET must contain at least 32 characters")
        return value

    @model_validator(mode="after")
    def validate_context7_pool(self) -> Self:
        if self.context7_max_keepalive_connections > self.context7_max_connections:
            raise ValueError(
                "CONTEXT7_MAX_KEEPALIVE_CONNECTIONS cannot exceed CONTEXT7_MAX_CONNECTIONS"
            )
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()  # pyright: ignore[reportCallIssue]
