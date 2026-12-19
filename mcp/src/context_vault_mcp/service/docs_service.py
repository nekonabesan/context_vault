from loguru import logger

from context_vault_mcp.api.schemas import SearchHit, SearchRequest
from context_vault_mcp.client import BackendAPIError, ContextVaultClient
from context_vault_mcp.config.settings import Settings, get_settings


class DocsQueryService:
    """ドキュメント検索およびライブラリ情報整形を担うサービスクラス"""

    def __init__(
        self,
        client: ContextVaultClient | None = None,
        settings: Settings | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._client = client or ContextVaultClient(settings=self._settings)

    async def get_formatted_libraries(self) -> str:
        try:
            libraries = await self._client.fetch_libraries()
        except Exception as exc:
            logger.exception("Failed to fetch libraries from backend")
            return f"エラー: ライブラリ一覧の取得に失敗しました ({exc})"

        if not libraries:
            return "現在登録されているドキュメントライブラリはありません。"

        lines = ["登録済みドキュメントライブラリ一覧:"]
        for lib in libraries:
            lines.append(f"- {lib.library} (ファイル数: {lib.files}, チャンク数: {lib.chunks})")
        return "\n".join(lines)

    async def search_formatted_docs(
        self,
        query: str,
        library: str | None = None,
        limit: int | None = None,
    ) -> str:
        resolved_limit = self._normalize_limit(limit)
        request = SearchRequest(
            query=query,
            library=library,
            limit=resolved_limit,
        )

        try:
            hits = await self._client.fetch_search_hits(request)
        except BackendAPIError as exc:
            return f"エラー: ドキュメント検索APIがエラーを返しました ({exc})"
        except Exception as exc:
            logger.exception("Failed to search docs from backend")
            return f"エラー: Backend サーバーへの接続に失敗しました ({exc})"

        if not hits:
            target = f"ライブラリ '{library}'" if library else "全ライブラリ"
            return f"{target} から '{query}' に一致するドキュメントは見つかりませんでした。"

        return self._format_hits(hits)

    def _normalize_limit(self, limit: int | None) -> int:
        if limit is None:
            return self._settings.search_default_limit
        return max(
            self._settings.search_min_limit,
            min(limit, self._settings.search_max_limit),
        )

    @staticmethod
    def _format_hits(hits: list[SearchHit]) -> str:
        sections: list[str] = [f"検索結果 ({len(hits)}件):"]
        for idx, hit in enumerate(hits, start=1):
            headers = [h for h in (hit.h1, hit.h2, hit.h3) if h]
            header_path = " > ".join(headers) if headers else "(見出しなし)"
            sections.append(
                f"\n--- [{idx}] {hit.library} / {hit.relative_path} (score: {hit.score:.3f}) ---\n"
                f"セクション: {header_path}\n"
                f"{hit.text.strip()}"
            )
        return "\n".join(sections)
