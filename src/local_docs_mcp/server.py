from __future__ import annotations

from functools import lru_cache
from typing import Any

from fastmcp import FastMCP
from openai import OpenAI
from qdrant_client import QdrantClient, models

from local_docs_mcp.config import load_settings

mcp = FastMCP("local-docs")


@lru_cache(maxsize=1)
def _clients() -> tuple[QdrantClient, OpenAI]:
    settings = load_settings()
    return (
        QdrantClient(url=settings.qdrant_url),
        OpenAI(
            base_url=settings.strata_base_url,
            api_key=settings.strata_api_key or "local",
        ),
    )


def _scroll_payloads(client: QdrantClient, collection: str) -> list[dict[str, Any]]:
    if not client.collection_exists(collection):
        return []
    payloads: list[dict[str, Any]] = []
    offset = None
    while True:
        records, offset = client.scroll(
            collection_name=collection,
            limit=256,
            offset=offset,
            with_payload=True,
            with_vectors=False,
        )
        payloads.extend(record.payload or {} for record in records)
        if offset is None:
            return payloads


@mcp.tool
def list_libraries() -> list[dict[str, str]]:
    """List documentation libraries and indexed versions."""
    settings = load_settings()
    client, _ = _clients()
    versions = {
        (payload.get("library"), payload.get("version"))
        for payload in _scroll_payloads(client, settings.collection)
        if payload.get("library") and payload.get("version")
    }
    return [
        {"name": name, "version": version}
        for name, version in sorted(versions)
    ]


@mcp.tool
def search_docs(query: str, library: str | None = None, limit: int = 5) -> list[dict[str, Any]]:
    """Search indexed documentation and return matching chunks with source metadata."""
    if not query.strip():
        raise ValueError("query must not be empty")
    if not 1 <= limit <= 50:
        raise ValueError("limit must be between 1 and 50")

    settings = load_settings()
    client, embeddings = _clients()
    if not client.collection_exists(settings.collection):
        return []
    embedding = embeddings.embeddings.create(
        model=settings.embedding_model,
        input=query,
    ).data[0].embedding
    query_filter = (
        models.Filter(
            must=[
                models.FieldCondition(
                    key="library", match=models.MatchValue(value=library)
                )
            ]
        )
        if library
        else None
    )
    response = client.query_points(
        collection_name=settings.collection,
        query=embedding,
        query_filter=query_filter,
        limit=limit,
        with_payload=True,
    )
    return [
        {**(point.payload or {}), "score": point.score}
        for point in response.points
    ]


def main() -> None:
    settings = load_settings()
    if settings.mcp_transport == "stdio":
        mcp.run(transport="stdio")
    elif settings.mcp_transport == "http":
        mcp.run(transport="http", host=settings.mcp_host, port=settings.mcp_port)
    else:
        raise ValueError("MCP_TRANSPORT must be 'http' or 'stdio'")


if __name__ == "__main__":
    main()
