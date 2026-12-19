from typing import Any

import httpx
from loguru import logger
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from context_vault_mcp.api.schemas import LibrarySummary, SearchHit, SearchRequest
from context_vault_mcp.config.settings import Settings, get_settings


class BackendAPIError(Exception):
    """Backend API がエラーレスポンスを返却した場合の例外"""


class ContextVaultClient:
    """Context Vault Backend API との非同期 HTTP 通信クライアント"""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()
        self._base_url = self._settings.backend_base_url.rstrip("/")
        self._timeout = self._settings.backend_timeout_sec

    async def _request(
        self,
        method: str,
        path: str,
        json_body: dict[str, Any] | None = None,
    ) -> Any:
        url = f"{self._base_url}{path}"

        @retry(
            stop=stop_after_attempt(self._settings.backend_max_retries),
            wait=wait_exponential(
                multiplier=self._settings.backend_retry_min_wait_sec,
                min=self._settings.backend_retry_min_wait_sec,
                max=self._settings.backend_retry_max_wait_sec,
            ),
            retry=retry_if_exception_type((httpx.ConnectError, httpx.TimeoutException)),
            reraise=True,
        )
        async def _execute() -> Any:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                response = await client.request(method=method, url=url, json=json_body)
                if response.status_code >= 400:
                    logger.error(f"Backend API error [{response.status_code}] {url}: {response.text}")
                    raise BackendAPIError(f"Backend API returned {response.status_code}: {response.text}")
                return response.json()

        return await _execute()

    async def fetch_libraries(self) -> list[LibrarySummary]:
        data = await self._request("GET", "/libraries")
        return [LibrarySummary.model_validate(item) for item in data]

    async def fetch_search_hits(self, request: SearchRequest) -> list[SearchHit]:
        payload = request.model_dump(exclude_none=True)
        data = await self._request("POST", "/search", json_body=payload)
        return [SearchHit.model_validate(item) for item in data]
