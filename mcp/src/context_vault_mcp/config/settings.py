from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# mcp/ ディレクトリ直下の .env を絶対パスで解決
MCP_ROOT_DIR = Path(__file__).resolve().parents[3]
ENV_FILE_PATH = MCP_ROOT_DIR / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ENV_FILE_PATH,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Backend API 接続設定
    backend_base_url: str = Field(...)
    backend_timeout_sec: float = Field(..., gt=0)
    backend_max_retries: int = Field(..., ge=1)
    backend_retry_min_wait_sec: float = Field(..., ge=0)
    backend_retry_max_wait_sec: float = Field(..., gt=0)

    # MCP サーバー起動設定
    mcp_server_name: str = Field(...)
    mcp_transport: Literal["streamable-http", "sse", "stdio"] = Field(...)
    mcp_host: str = Field(...)
    mcp_port: int = Field(..., ge=1, le=65535)

    # 検索パラメータ制限設定
    search_default_limit: int = Field(..., ge=1)
    search_min_limit: int = Field(..., ge=1)
    search_max_limit: int = Field(..., ge=1)

    # ログ設定
    log_level: str = Field(...)


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
