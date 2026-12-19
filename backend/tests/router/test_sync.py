from unittest.mock import MagicMock
from fastapi.testclient import TestClient

from context_vault.models import SyncJob
from context_vault.services.indexer import SourceConfig


def test_trigger_sync_and_not_found(client: TestClient, mock_indexer: MagicMock) -> None:
    sources = [
        SourceConfig.from_url("https://github.com/fastapi/fastapi"),
        SourceConfig.from_url("https://github.com/langchain-ai/langgraph"),
    ]
    mock_indexer.load_sources.return_value = sources

    res_404 = client.post("/sync", params={"library": "unknown"})
    assert res_404.status_code == 404

    res_ok = client.post("/sync", params={"library": "fastapi"})
    assert res_ok.status_code == 200
    assert res_ok.json() == {"queued_libraries": ["fastapi"]}
    mock_indexer.sync_source.assert_called_once_with(sources[0])


def test_list_jobs(client: TestClient, db_session_factory) -> None:
    with db_session_factory() as db:
        db.add(SyncJob(library_name="fastapi", status="SUCCESS", files_processed=3, chunks_upserted=15))
        db.commit()

    res = client.get("/jobs")
    assert res.status_code == 200
    jobs = res.json()
    assert len(jobs) == 1
    assert jobs[0]["library_name"] == "fastapi"
    assert jobs[0]["chunks_upserted"] == 15