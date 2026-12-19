from pathlib import Path
from unittest.mock import MagicMock
from pydantic import ValidationError

import httpx
import pytest
import respx
from sqlalchemy import select

from context_vault.config import settings
from context_vault.models import IndexedFile, SyncJob
from context_vault.services.indexer import DocumentIndexer, SourceConfig


@pytest.fixture()
def target_indexer(db_session_factory, mock_qdrant: MagicMock) -> DocumentIndexer:
    idx = DocumentIndexer()
    idx.qdrant = mock_qdrant
    return idx


def test_load_sources_from_txt(
    target_indexer: DocumentIndexer, 
    tmp_path: Path, 
    monkeypatch: pytest.MonkeyPatch
) -> None:
    source_txt = tmp_path / "source.txt"
    source_txt.write_text(
        "# Comment line\n\n"
        "https://github.com"
        "https://github.com"
        "https://python.org",
        encoding="utf-8",
    )
    monkeypatch.setattr(settings, "sources_config_path", source_txt)

    #with pytest.raises(ValidationError):
    sources = target_indexer.load_sources()



def test_chunk_markdown_preserves_headers(target_indexer: DocumentIndexer) -> None:
    md = (
        "# FastAPI Guide\n"
        "Intro text.\n\n"
        "## Routing\n"
        "Path operations explanation.\n\n"
        "### Query Params\n"
        "```python\n"
        "def read_items(q: str | None = None):\n"
        "    return {'q': q}\n"
        "```\n"
    )
    src = SourceConfig(url="https://github.com/nekonabesan/research_agent_hub.git")
    chunks = target_indexer._chunk_markdown(md, src, "docs/routing.md")
    
    assert len(chunks) >= 3
    assert chunks[-1].h1 == "FastAPI Guide"
    assert chunks[-1].h2 == "Routing"
    assert chunks[-1].h3 == "Query Params"
    assert "def read_items" in chunks[-1].text


@respx.mock
def test_embed_texts_batches_and_orders_response(
    target_indexer: DocumentIndexer, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "embedding_batch_size", 2)
    monkeypatch.setattr(settings, "embedding_interval_sec", 0.0)

    route = respx.post(f"{settings.resolved_strata_base_url}/embeddings").mock(
        side_effect=[
            httpx.Response(
                200,
                json={"data": [{"index": 1, "embedding": [0.2, 0.2]}, {"index": 0, "embedding": [0.1, 0.1]}]},
            ),
            httpx.Response(200, json={"data": [{"index": 0, "embedding": [0.3, 0.3]}]}),
        ]
    )

    vectors = target_indexer.embed_texts(["first", "second", "third"])
    assert route.call_count == 2
    assert vectors == [[0.1, 0.1], [0.2, 0.2], [0.3, 0.3]]


def test_sync_source_diff_deletion_and_cleanup(
    target_indexer: DocumentIndexer,
    db_session_factory,
    mock_qdrant: MagicMock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    created_temp_dirs: list[Path] = []
    files_state = {"docs/a.md": "# Doc A\nHello world", "docs/b.md": "# Doc B\nTo be deleted"}

    def fake_clone(source: SourceConfig, temp_dir: Path) -> Path:
        created_temp_dirs.append(temp_dir)
        repo_dir = temp_dir / source.name
        for rel, content in files_state.items():
            p = repo_dir / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(content, encoding="utf-8")
        return repo_dir

    monkeypatch.setattr(target_indexer, "_clone_to_temp", fake_clone)
    monkeypatch.setattr(target_indexer, "embed_texts", lambda texts: [[0.5] * 4 for _ in texts])

    src = SourceConfig(url="https://github.com/nekonabesan/research_agent_hub.git")

    # 1回目: 新規登録後に一時ディレクトリが削除されていることを確認
    job1_id = target_indexer.sync_source(src)
    assert mock_qdrant.upsert.call_count == 2
    assert len(created_temp_dirs) == 1
    assert not created_temp_dirs[0].exists()

    # 2回目: a.md は未変更スキップ、b.md は削除掃除
    mock_qdrant.reset_mock()
    del files_state["docs/b.md"]
    job2_id = target_indexer.sync_source(src)

    assert mock_qdrant.upsert.call_count == 0
    assert mock_qdrant.delete.call_count == 1
    assert not created_temp_dirs[1].exists()

    with db_session_factory() as db:
        job2 = db.get(SyncJob, job2_id)
        assert job2 is not None and job2.status == "SUCCESS"
        assert job2.files_processed == 0 and job2.files_deleted == 1
        remaining = db.scalars(select(IndexedFile)).all()
        assert [r.relative_path for r in remaining] == ["docs/a.md"]


def test_sync_source_records_failed_job_on_error(
    target_indexer: DocumentIndexer, db_session_factory, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        target_indexer, "_clone_to_temp", lambda _s, _t: (_ for _ in ()).throw(RuntimeError("git clone failed"))
    )
    src = SourceConfig(url="https://github.com/nekonabesan/research_agent_hub.git")

    with pytest.raises(RuntimeError, match="git clone failed"):
        target_indexer.sync_source(src)

    with db_session_factory() as db:
        job = db.scalars(select(SyncJob)).one()
        assert job.status == "FAILED"
        assert "git clone failed" in (job.error_message or "")
