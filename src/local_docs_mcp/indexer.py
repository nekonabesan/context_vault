from __future__ import annotations

import hashlib
import logging
import re
import uuid
from pathlib import Path
from typing import Any

from git import Repo
from langchain_text_splitters import RecursiveCharacterTextSplitter
from openai import OpenAI
from qdrant_client import QdrantClient, models

from local_docs_mcp.config import Source, load_settings, load_sources

logger = logging.getLogger(__name__)
POINT_NAMESPACE = uuid.UUID("2ccff652-96f2-4c35-96d2-8e55f4962095")
MARKDOWN_EXTENSIONS = {".md", ".markdown", ".mdx"}
TEXT_EXTENSIONS = MARKDOWN_EXTENSIONS | {".rst", ".txt"}
DOCUMENT_EXTENSIONS = MARKDOWN_EXTENSIONS | {
    ".docx",
    ".htm",
    ".html",
    ".pdf",
    ".rst",
    ".txt",
}


def split_markdown(text: str, chunk_size: int) -> list[dict[str, Any]]:
    if chunk_size < 1:
        raise ValueError("chunk_size must be a positive integer")
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=min(100, chunk_size // 10),
        add_start_index=False,
    )
    chunks: list[dict[str, Any]] = []
    headings: dict[int, str] = {}
    section_blocks: list[tuple[str, bool]] = []
    lines: list[str] = []
    in_fence = False
    fence_marker: str | None = None
    fence_length = 0

    def flush_block() -> None:
        if lines:
            block = "\n".join(lines).strip()
            if block:
                section_blocks.append((block, block.startswith(("```", "~~~"))))
            lines.clear()

    def flush_code_block() -> None:
        if lines:
            section_blocks.append(("\n".join(lines), True))
            lines.clear()

    def flush_section() -> None:
        flush_block()
        context = "\n".join(
            f"{'#' * level} {heading}" for level, heading in headings.items()
        )
        current = ""
        for block, is_code in section_blocks:
            pieces = [block] if is_code or len(block) <= chunk_size else splitter.split_text(block)
            for piece in pieces:
                candidate = f"{current}\n\n{piece}".strip() if current else piece
                if current and len(candidate) > chunk_size:
                    chunks.append(
                        {
                            "content": f"{context}\n\n{current}".strip(),
                            "headings": headings.copy(),
                        }
                    )
                    current = piece
                else:
                    current = candidate
        if current:
            chunks.append(
                {
                    "content": f"{context}\n\n{current}".strip(),
                    "headings": headings.copy(),
                }
            )
        section_blocks.clear()

    for line in text.splitlines():
        if not in_fence:
            fence = re.match(r"^\s*(`{3,}|~{3,})", line)
            if fence:
                flush_block()
                in_fence = True
                fence_marker = fence.group(1)[0]
                fence_length = len(fence.group(1))
                lines.append(line)
                continue
            heading = None
            if len(line) - len(line.lstrip()) <= 3 and line.lstrip().startswith("#"):
                line = line.lstrip()
                heading = re.match(r"^(#{1,3})\s+(.+?)\s*#*\s*$", line)
            if heading:
                flush_section()
                level = len(heading.group(1))
                headings[level] = heading.group(2).strip()
                for deeper_level in range(level + 1, 4):
                    headings.pop(deeper_level, None)
                continue
            if not line.strip():
                flush_block()
                continue
        else:
            lines.append(line)
            if re.match(
                rf"^\s*{re.escape(fence_marker or '')}{{{fence_length},}}\s*$",
                line,
            ):
                in_fence = False
                fence_marker = None
                fence_length = 0
                flush_code_block()
            continue
        lines.append(line)

    flush_section()
    return chunks


def _read_document(path: Path) -> str:
    if path.suffix.lower() in TEXT_EXTENSIONS:
        return path.read_text(encoding="utf-8", errors="replace")
    from markitdown import MarkItDown

    return MarkItDown().convert(str(path)).text_content


def _document_files(docs_root: Path, repository_root: Path) -> dict[str, tuple[str, str]]:
    files: dict[str, tuple[str, str]] = {}
    for path in docs_root.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in DOCUMENT_EXTENSIONS:
            continue
        resolved = path.resolve()
        if not resolved.is_relative_to(repository_root):
            logger.warning("Skipping document outside repository: %s", path)
            continue
        raw = resolved.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        files[path.relative_to(repository_root).as_posix()] = (digest, _read_document(resolved))
    return files


def _existing_points(
    client: QdrantClient, collection: str, source: Source
) -> dict[str, list[Any]]:
    if not client.collection_exists(collection):
        return {}
    existing: dict[str, list[Any]] = {}
    offset = None
    while True:
        records, offset = client.scroll(
            collection_name=collection,
            limit=256,
            offset=offset,
            with_payload=True,
            with_vectors=False,
        )
        for record in records:
            payload = record.payload or {}
            if payload.get("library") == source.name and payload.get("version") == source.version:
                existing.setdefault(payload.get("path", ""), []).append(record)
        if offset is None:
            break
    return existing


def index_source(
    source: Source,
    repository_root: Path,
    client: QdrantClient,
    embeddings: OpenAI,
    collection: str,
    embedding_model: str,
    chunk_size: int = 1200,
) -> dict[str, int]:
    repository_root = repository_root.resolve()
    docs_root = (repository_root / source.docs_dir).resolve()
    if not docs_root.is_relative_to(repository_root) or not docs_root.is_dir():
        raise ValueError(f"documentation directory does not exist inside repository: {source.docs_dir}")

    documents = _document_files(docs_root, repository_root)
    existing = _existing_points(client, collection, source)
    changed = {
        path: (digest, text)
        for path, (digest, text) in documents.items()
        if not existing.get(path)
        or any(record.payload.get("sha256") != digest for record in existing[path])
    }
    stale_ids = [
        record.id
        for path, records in existing.items()
        if path not in documents or path in changed
        for record in records
    ]

    pending: list[tuple[str, str, int, dict[str, Any]]] = []
    for path, (digest, text) in changed.items():
        for chunk_index, chunk in enumerate(split_markdown(text, chunk_size)):
            payload = {
                "library": source.name,
                "version": source.version,
                "path": path,
                "sha256": digest,
                "content": chunk["content"],
                "h1": chunk["headings"].get(1),
                "h2": chunk["headings"].get(2),
                "h3": chunk["headings"].get(3),
            }
            pending.append((path, digest, chunk_index, payload))

    vectors: list[list[float]] = []
    for start in range(0, len(pending), 64):
        response = embeddings.embeddings.create(
            model=embedding_model,
            input=[item[3]["content"] for item in pending[start : start + 64]],
        )
        vectors.extend([item.embedding for item in response.data])

    if pending and not client.collection_exists(collection):
        client.create_collection(
            collection_name=collection,
            vectors_config=models.VectorParams(
                size=len(vectors[0]), distance=models.Distance.COSINE
            ),
        )
    if stale_ids:
        client.delete(collection_name=collection, points_selector=stale_ids)
    if pending:
        points = [
            models.PointStruct(
                id=str(uuid.uuid5(POINT_NAMESPACE, f"{source.name}:{source.version}:{path}:{index}")),
                vector=vector,
                payload=payload,
            )
            for (path, _, index, payload), vector in zip(pending, vectors, strict=True)
        ]
        client.upsert(collection_name=collection, points=points, wait=True)

    return {
        "files": len(documents),
        "changed": len(changed),
        "chunks": len(pending),
        "deleted_chunks": len(stale_ids),
    }


def sync_source(source: Source, cache_root: Path) -> Path:
    repository_path = cache_root / source.name
    if repository_path.exists():
        repository = Repo(repository_path)
        if source.branch:
            repository.git.checkout(source.branch)
            repository.remotes.origin.pull(source.branch)
        else:
            repository.remotes.origin.pull()
    else:
        repository_path.parent.mkdir(parents=True, exist_ok=True)
        Repo.clone_from(source.repo, repository_path, branch=source.branch)
    return repository_path


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    settings = load_settings()
    if not settings.embedding_model:
        raise ValueError("EMBEDDING_MODEL must be set")
    client = QdrantClient(url=settings.qdrant_url)
    embeddings = OpenAI(
        base_url=settings.strata_base_url,
        api_key=settings.strata_api_key or "local",
    )
    for source in load_sources(settings.sources_file):
        repository = sync_source(source, settings.repos_cache)
        result = index_source(
            source,
            repository,
            client,
            embeddings,
            settings.collection,
            settings.embedding_model,
            settings.chunk_size,
        )
        logger.info("%s: %s", source.name, result)


if __name__ == "__main__":
    main()
