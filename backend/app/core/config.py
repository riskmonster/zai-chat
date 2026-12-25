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
    context7_transport: Literal["mcp_sdk", "legacy_http"] = "mcp_sdk"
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
    run_execution_mode: Literal["queue", "inline"] = "queue"
    run_event_poll_interval_seconds: float = Field(default=0.5, gt=0, le=5)
    run_worker_lease_seconds: int = Field(default=90, ge=30, le=900)
    run_max_attempts: int = Field(default=3, ge=1, le=10)
    run_sse_heartbeat_seconds: float = Field(default=15.0, gt=0, le=120)
    legacy_sync_messages_enabled: bool = False
    llm_request_timeout_seconds: float = Field(default=60.0, gt=0, le=300)
    llm_max_tokens: int = Field(default=2048, ge=1, le=32768)
    llm_context_message_limit: int = Field(default=20, ge=1, le=100)
    transcription_model: str = Field(default="whisper-1", min_length=1, max_length=128)
    transcription_timeout_seconds: float = Field(default=120.0, gt=0, le=300)
    transcription_max_bytes: int = Field(default=10 * 1024 * 1024, ge=1024, le=50 * 1024 * 1024)
    file_parse_max_bytes: int = Field(default=20 * 1024 * 1024, ge=1024, le=50 * 1024 * 1024)
    file_parse_document_max_bytes: int = Field(
        default=50 * 1024 * 1024, ge=1024, le=150 * 1024 * 1024
    )
    file_parse_max_chars: int = Field(default=100_000, ge=1000, le=500_000)
    file_parse_ocr_max_pages: int = Field(default=50, ge=1, le=500)
    file_parse_ocr_dpi: int = Field(default=200, ge=72, le=400)
    file_parse_ocr_time_budget_seconds: float = Field(default=120.0, gt=0, le=600)
    file_parse_llm_timeout_seconds: float = Field(default=180.0, gt=0, le=600)
    file_export_max_chars: int = Field(default=200_000, ge=1000, le=1_000_000)
    file_storage_dir: str = "data/files"
    translation_upload_max_bytes: int = Field(
        default=150 * 1024 * 1024, ge=1024 * 1024, le=500 * 1024 * 1024
    )
    translation_max_pages: int = Field(default=500, ge=1, le=2000)
    translation_page_concurrency: int = Field(default=4, ge=1, le=32)
    translation_storage_dir: str = "data/translations"
    translation_page_max_tokens: int = Field(default=8192, ge=1024, le=32768)
    translation_llm_timeout_seconds: float = Field(default=180.0, gt=0, le=600)
    translation_render_dpi: int = Field(default=200, ge=72, le=400)
    translation_glossary_db: str = "data/jmed-dict/jmed_terms.db"
    platform_llm_api_key: SecretStr = SecretStr("")
    platform_llm_base_url: str = ""
    platform_llm_model: str = ""
    platform_llm_enabled: bool = True
    platform_llm_daily_message_limit: int = Field(default=100, ge=1, le=100000)
    tool_notes_total_chars: int = Field(default=6000, ge=500, le=50000)
    tool_note_max_chars: int = Field(default=3000, ge=200, le=20000)
    medrag_corpus_root: str = ""
    medrag_chunk_chars: int = Field(default=1200, ge=200, le=10000)
    medrag_search_top_k: int = Field(default=8, ge=1, le=50)
    mcp_modules: str = "*"
    mcp_internal_token: SecretStr = SecretStr("")
    answer_check_max_list_items: int = Field(default=5, ge=1, le=20)
    answer_check_max_line_chars: int = Field(default=72, ge=20, le=500)
    jwt_secret: SecretStr
    jwt_issuer: str = "zai-wp-chat-api"
    jwt_audience: str = "zai-wp-chat-mini-program"
    access_token_ttl_seconds: int = Field(default=900, ge=60, le=86400)
    refresh_token_ttl_seconds: int = Field(default=2_592_000, ge=3600)
    jwt_leeway_seconds: int = Field(default=30, ge=0, le=300)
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
