from pathlib import Path
from pydantic import computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[4]
CONFIG_DIR = Path(__file__).resolve().parent


class Settings(BaseSettings):
    # パス設定
    project_root: Path = PROJECT_ROOT
    sources_config_path: Path = CONFIG_DIR / "source.txt"
    log_dir: Path = PROJECT_ROOT / "logs"

    # PostgreSQL Settings
    postgres_user: str = "context_vault"
    postgres_password: str = "changeme_secret_password"
    postgres_db: str = "context_vault"
    postgres_host: str = "localhost"
    postgres_port: int = 35432

    # Qdrant Settings
    qdrant_host: str = "localhost"
    qdrant_port: int = 36333
    qdrant_grpc_port: int = 36334
    qdrant_collection: str = "official_docs"

    # Backend Settings
    backend_port: int = 38080

    # Strata Settings
    strata_base_url: str = "http://localhost:8081/v1"
    strata_api_key: str = "dummy-key"
    embedding_model: str = "your-embedding-model"
    embedding_dim: int = 768
    embedding_batch_size: int = 16
    embedding_interval_sec: float = 0.2

    # チャンキング設定
    chunk_size: int = 1200
    chunk_overlap: int = 150

    @computed_field
    @property
    def database_url(self) -> str:
        return (
            f"postgresql+psycopg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @computed_field
    @property
    def qdrant_url(self) -> str:
        return f"http://{self.qdrant_host}:{self.qdrant_port}"

    @computed_field
    @property
    def qdrant_collection_name(self) -> str:
        return self.qdrant_collection

    @computed_field
    @property
    def resolved_strata_base_url(self) -> str:
        return self.strata_base_url.replace("docker.internal", "localhost")

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / "container_arm" / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
