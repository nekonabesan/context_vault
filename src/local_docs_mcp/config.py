from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


@dataclass(frozen=True)
class Settings:
    qdrant_url: str
    collection: str
    strata_base_url: str
    strata_api_key: str
    embedding_model: str
    repos_cache: Path
    sources_file: Path
    chunk_size: int
    mcp_host: str
    mcp_port: int
    mcp_transport: str


@dataclass(frozen=True)
class Source:
    name: str
    repo: str
    docs_dir: str
    version: str
    branch: str | None = None


def load_settings() -> Settings:
    chunk_size = int(os.getenv("CHUNK_SIZE", "1200"))
    if chunk_size < 1:
        raise ValueError("CHUNK_SIZE must be a positive integer")
    return Settings(
        qdrant_url=os.getenv("QDRANT_URL", "http://localhost:6333"),
        collection=os.getenv("QDRANT_COLLECTION", "official_docs"),
        strata_base_url=os.getenv(
            "STRATA_BASE_URL", "http://host.docker.internal:8001/v1"
        ),
        strata_api_key=os.getenv("STRATA_API_KEY", ""),
        embedding_model=os.getenv("EMBEDDING_MODEL", ""),
        repos_cache=Path(os.getenv("REPOS_CACHE", "repos_cache")),
        sources_file=Path(os.getenv("SOURCES_FILE", "config/sources.yaml")),
        chunk_size=chunk_size,
        mcp_host=os.getenv("MCP_HOST", "0.0.0.0"),
        mcp_port=int(os.getenv("MCP_PORT", "8000")),
        mcp_transport=os.getenv("MCP_TRANSPORT", "http"),
    )


def load_sources(path: Path) -> list[Source]:
    with path.open(encoding="utf-8") as file:
        config: Any = yaml.safe_load(file) or {}

    if not isinstance(config, dict):
        raise ValueError("sources.yaml must contain a mapping")
    raw_sources = config.get("sources", [])
    if not isinstance(raw_sources, list):
        raise ValueError("sources.yaml must contain a list named 'sources'")

    sources: list[Source] = []
    for item in raw_sources:
        if not isinstance(item, dict):
            raise ValueError("each source must be a mapping")
        name, repo, docs_dir, version = (
            item.get("name"),
            item.get("repo"),
            item.get("docs_dir"),
            item.get("version"),
        )
        if not all(isinstance(value, str) and value.strip() for value in (name, repo, docs_dir, version)):
            raise ValueError("each source needs non-empty name, repo, docs_dir, and version")
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", name):
            raise ValueError(f"invalid source name: {name!r}")
        branch = item.get("branch")
        if branch is not None and (not isinstance(branch, str) or not branch.strip()):
            raise ValueError(f"invalid branch for source {name!r}")
        sources.append(Source(name, repo, docs_dir, version, branch))
    return sources
