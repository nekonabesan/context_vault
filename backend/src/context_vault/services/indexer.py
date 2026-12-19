import hashlib
import tempfile
import time
import uuid
from pathlib import Path
from urllib.parse import urlparse

import httpx
from git import Repo
from langchain_text_splitters import (
    MarkdownHeaderTextSplitter, 
    RecursiveCharacterTextSplitter
)
from loguru import logger
from markitdown import MarkItDown
from pydantic import BaseModel, Field
from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance, 
    FieldCondition, 
    Filter, 
    MatchValue, 
    PointStruct, 
    VectorParams
)
from sqlalchemy import select
from pydantic import ValidationError

from context_vault.config import settings
from context_vault.models import (
    ChunkPayload, 
    IndexedFile, 
    SessionLocal, 
    SyncJob, 
    utcnow
)
from context_vault.models.source import (
    SourceConfig,
    ChunkPayload,
    DOC_EXTENSIONS,
)


NAMESPACE_CONTEXT_VAULT = uuid.UUID("6ba7b810-9dad-11d1-80b4-00c04fd430c8")


class DocumentIndexer:
    def __init__(self) -> None:
        self.qdrant = QdrantClient(url=settings.qdrant_url)
        self.md_converter = MarkItDown()
        self.header_splitter = MarkdownHeaderTextSplitter(
            headers_to_split_on=[("#", "h1"), ("##", "h2"), ("###", "h3")],
            strip_headers=False,
        )
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=settings.chunk_size,
            chunk_overlap=settings.chunk_overlap,
            separators=["\n```\n", "\n\n", "\n", " ", ""],
        )

    def ensure_collection(self) -> None:
        collections = [c.name for c in self.qdrant.get_collections().collections]
        if settings.qdrant_collection_name not in collections:
            logger.info("Creating Qdrant collection: {}", settings.qdrant_collection_name)
            self.qdrant.create_collection(
                collection_name=settings.qdrant_collection_name,
                vectors_config=VectorParams(size=settings.embedding_dim, distance=Distance.COSINE),
            )

    def load_sources(self) -> list[SourceConfig]:
        if not settings.sources_config_path.exists():
            logger.warning("source.txt not found: {}", settings.sources_config_path)
            return []

        sources: list[SourceConfig] = []
        for line_no, line in enumerate(
            settings.sources_config_path.read_text(encoding="utf-8").splitlines(), start=1
        ):
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            try:
                sources.append(SourceConfig(url=stripped))
            except ValidationError as exc:
                logger.warning(
                    "Invalid URL in source.txt (line {}): '{}' - {}",
                    line_no,
                    stripped,
                    exc.errors()[0]["msg"],
                )
        return sources


    def _clone_to_temp(self, source: SourceConfig, temp_dir: Path) -> Path:
        repo_dir = temp_dir / source.name
        clone_kwargs: dict = {"depth": 1}
        if source.branch:
            clone_kwargs["branch"] = source.branch

        logger.info("Cloning {} into temporary directory {}", source.repo_url, repo_dir)
        Repo.clone_from(source.repo_url, repo_dir, **clone_kwargs)
        return repo_dir

    def _collect_repo_files(self, repo_dir: Path, source: SourceConfig) -> dict[str, Path]:
        files: dict[str, Path] = {}
        exts = {ext.lower() for ext in source.extensions}

        # サブパス指定があればそこを、なければ docs/ を優先し、無ければリポジトリ全体を対象にする
        if source.subpath:
            search_root = repo_dir / source.subpath
        elif (repo_dir / "docs").is_dir():
            search_root = repo_dir / "docs"
        else:
            search_root = repo_dir

        if not search_root.exists():
            logger.warning("Target path not found in repo: {}", search_root)
            return files

        for path in search_root.rglob("*"):
            if ".git" in path.parts:
                continue
            if path.is_file() and path.suffix.lower() in exts:
                rel_path = path.relative_to(repo_dir).as_posix()
                files[rel_path] = path
        return files

    def _fetch_web_markdown(self, url: str) -> str:
        with httpx.Client(follow_redirects=True, timeout=60.0) as client:
            resp = client.get(url)
            resp.raise_for_status()
            suffix = Path(urlparse(url).path).suffix or ".html"
            with tempfile.NamedTemporaryFile(suffix=suffix, delete=True) as tmp_file:
                tmp_file.write(resp.content)
                tmp_file.flush()
                return self.md_converter.convert(tmp_file.name).text_content

    def _to_markdown(self, path: Path) -> str:
        if path.suffix.lower() in {".md", ".mdx", ".rst", ".txt"}:
            return path.read_text(encoding="utf-8", errors="ignore")
        return self.md_converter.convert(str(path)).text_content

    def _chunk_markdown(self, markdown_text: str, source: SourceConfig, rel_path: str) -> list[ChunkPayload]:
        header_docs = self.header_splitter.split_text(markdown_text)
        chunks: list[ChunkPayload] = []
        for doc in header_docs:
            for text in self.text_splitter.split_text(doc.page_content):
                if not text.strip():
                    continue
                chunks.append(
                    ChunkPayload(
                        text=text,
                        library=source.name,
                        version=source.version,
                        relative_path=rel_path,
                        h1=doc.metadata.get("h1", ""),
                        h2=doc.metadata.get("h2", ""),
                        h3=doc.metadata.get("h3", ""),
                    )
                )
        return chunks

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        headers = {"Authorization": f"Bearer {settings.strata_api_key}"}
        with httpx.Client(base_url=settings.resolved_strata_base_url, headers=headers, timeout=120.0) as client:
            for i in range(0, len(texts), settings.embedding_batch_size):
                batch = texts[i : i + settings.embedding_batch_size]
                resp = client.post(
                    "/embeddings",
                    json={"model": settings.embedding_model, "input": batch},
                )
                resp.raise_for_status()
                data = sorted(resp.json()["data"], key=lambda x: x["index"])
                vectors.extend([item["embedding"] for item in data])
                if i + settings.embedding_batch_size < len(texts):
                    time.sleep(settings.embedding_interval_sec)
        return vectors

    def _delete_file_points(self, library_name: str, rel_path: str) -> None:
        self.qdrant.delete(
            collection_name=settings.qdrant_collection_name,
            points_selector=Filter(
                must=[
                    FieldCondition(key="library", match=MatchValue(value=library_name)),
                    FieldCondition(key="relative_path", match=MatchValue(value=rel_path)),
                ]
            ),
        )

    def _upsert_document(
        self,
        db,
        source: SourceConfig,
        rel_path: str,
        md_text: str,
        existing: IndexedFile | None,
    ) -> int:
        file_hash = hashlib.sha256(md_text.encode("utf-8")).hexdigest()
        if existing and existing.sha256 == file_hash:
            return 0

        chunks = self._chunk_markdown(md_text, source, rel_path)
        if not chunks:
            return 0

        vectors = self.embed_texts([c.text for c in chunks])
        self._delete_file_points(source.name, rel_path)

        points = [
            PointStruct(
                id=str(uuid.uuid5(NAMESPACE_CONTEXT_VAULT, f"{source.name}:{rel_path}:{idx}")),
                vector=vec,
                payload=chunk.model_dump(),
            )
            for idx, (chunk, vec) in enumerate(zip(chunks, vectors))
        ]
        self.qdrant.upsert(collection_name=settings.qdrant_collection_name, points=points)

        if existing:
            existing.sha256 = file_hash
            existing.chunk_count = len(points)
        else:
            db.add(
                IndexedFile(
                    library_name=source.name,
                    relative_path=rel_path,
                    sha256=file_hash,
                    chunk_count=len(points),
                )
            )
        db.commit()
        return len(points)

    def sync_source(self, source: SourceConfig) -> int:
        self.ensure_collection()
        with SessionLocal() as db:
            job = SyncJob(library_name=source.name, status="RUNNING")
            db.add(job)
            db.commit()
            db.refresh(job)
            job_id = job.id

        logger.info("[Job #{}] Started sync for '{}' ({})", job_id, source.name, source.url)
        try:
            files_processed = 0
            files_deleted = 0
            chunks_upserted = 0

            if source.is_github:
                # 一時ディレクトリへクローンし、with ブロック終了時にディレクトリを自動削除
                with tempfile.TemporaryDirectory(prefix=f"ctx_vault_{source.name}_") as tmp_dir:
                    repo_dir = self._clone_to_temp(source, Path(tmp_dir))
                    current_files = self._collect_repo_files(repo_dir, source)
                    logger.info("[Job #{}] Collected {} files from {}", job_id, len(current_files), source.name)

                    with SessionLocal() as db:
                        existing_rows = db.scalars(
                            select(IndexedFile).where(IndexedFile.library_name == source.name)
                        ).all()
                        existing_map = {row.relative_path: row for row in existing_rows}

                        deleted_paths = set(existing_map.keys()) - set(current_files.keys())
                        for rel_path in deleted_paths:
                            self._delete_file_points(source.name, rel_path)
                            db.delete(existing_map[rel_path])
                        db.commit()
                        files_deleted = len(deleted_paths)

                        for rel_path, abs_path in current_files.items():
                            md_text = self._to_markdown(abs_path)
                            upserted = self._upsert_document(
                                db, source, rel_path, md_text, existing_map.get(rel_path)
                            )
                            if upserted > 0:
                                files_processed += 1
                                chunks_upserted += upserted
            else:
                # 一般Webページの場合
                md_text = self._fetch_web_markdown(source.url)
                rel_path = urlparse(source.url).path.lstrip("/") or "index.md"

                with SessionLocal() as db:
                    existing = db.scalar(
                        select(IndexedFile).where(
                            IndexedFile.library_name == source.name,
                            IndexedFile.relative_path == rel_path,
                        )
                    )
                    upserted = self._upsert_document(db, source, rel_path, md_text, existing)
                    if upserted > 0:
                        files_processed = 1
                        chunks_upserted = upserted

            with SessionLocal() as db:
                job = db.get(SyncJob, job_id)
                if job:
                    job.status = "SUCCESS"
                    job.files_processed = files_processed
                    job.files_deleted = files_deleted
                    job.chunks_upserted = chunks_upserted
                    job.finished_at = utcnow()
                    db.commit()

            logger.success(
                "[Job #{}] Finished '{}': processed={}, deleted={}, chunks={} (temp dir cleaned)",
                job_id,
                source.name,
                files_processed,
                files_deleted,
                chunks_upserted,
            )
            return job_id

        except Exception as exc:
            logger.exception("[Job #{}] Sync failed for '{}'", job_id, source.name)
            with SessionLocal() as db:
                job = db.get(SyncJob, job_id)
                if job:
                    job.status = "FAILED"
                    job.error_message = str(exc)
                    job.finished_at = utcnow()
                    db.commit()
            raise
