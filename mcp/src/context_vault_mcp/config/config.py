import sys

from loguru import logger

from context_vault_mcp.config.settings import Settings, get_settings


class AppConfig:
    """アプリケーション全体の初期化・設定管理クラス"""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    def setup_logging(self) -> None:
        logger.remove()
        # stdio モードでも MCP プロトコル通信を壊さないよう stderr へ出力
        logger.add(sys.stderr, level=self.settings.log_level)


def configure_logging(settings: Settings | None = None) -> None:
    AppConfig(settings).setup_logging()
