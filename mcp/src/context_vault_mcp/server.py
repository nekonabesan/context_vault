import argparse
from typing import Annotated

from fastmcp import FastMCP
from loguru import logger
from pydantic import Field

from context_vault_mcp.config.config import configure_logging
from context_vault_mcp.config.settings import get_settings
from context_vault_mcp.service.docs_service import DocsQueryService

settings = get_settings()
docs_service = DocsQueryService(settings=settings)

mcp = FastMCP(
    name=settings.mcp_server_name,
    instructions=(
        "ローカルのベクトルデータベースに登録されているプログラミング言語やフレームワークの"
        "公式ドキュメントを検索するツールです。実装仕様やAPIの正確な使い方を確認したい場合は、"
        "まず list_libraries で利用可能なライブラリを確認し、search_docs で公式ドキュメントを検索してください。"
    ),
)


@mcp.tool()
async def list_libraries() -> str:
    """ベクトルデータベースに登録されている公式ドキュメントライブラリの一覧とチャンク数を取得します。"""
    return await docs_service.get_formatted_libraries()


@mcp.tool()
async def search_docs(
    query: Annotated[str, Field(description="検索したい仕様、関数名、エラーメッセージ、概念などのクエリ")],
    library: Annotated[
        str | None,
        Field(description="検索対象のライブラリ名（例: 'pydantic', 'fastapi'）。指定しない場合は全ライブラリから検索します"),
    ] = None,
    limit: Annotated[
        int | None,
        Field(description="取得する検索結果の最大件数（未指定時はデフォルト設定値を使用）"),
    ] = None,
) -> str:
    """公式ドキュメントのベクトルデータベースから関連する仕様やコード例を検索します。"""
    return await docs_service.search_formatted_docs(
        query=query,
        library=library,
        limit=limit,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Context Vault MCP Server")
    parser.add_argument(
        "--transport",
        choices=["streamable-http", "sse", "stdio"],
        default=settings.mcp_transport,
        help="MCP トランスポート方式",
    )
    parser.add_argument("--host", default=settings.mcp_host, help="バインドホスト")
    parser.add_argument("--port", type=int, default=settings.mcp_port, help="リッスンポート")
    args = parser.parse_args()

    configure_logging(settings)

    if args.transport == "stdio":
        logger.info("Starting Context Vault MCP Server (transport=stdio)")
        mcp.run(transport="stdio")
    else:
        logger.info(
            f"Starting Context Vault MCP Server "
            f"(transport={args.transport}, http://{args.host}:{args.port}/mcp)"
        )
        mcp.run(transport=args.transport, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
