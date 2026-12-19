from types import SimpleNamespace
from unittest.mock import MagicMock
import pytest
from fastapi.testclient import TestClient

from context_vault.models import IndexedFile


def test_health(client: TestClient) -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_list_libraries(client: TestClient, db_session_factory) -> None:
    with db_session_factory() as db:
        db.add(IndexedFile(library_name="fastapi", relative_path="docs/a.md", sha256="1" * 64, chunk_count=10))
        db.add(IndexedFile(library_name="fastapi", relative_path="docs/b.md", sha256="2" * 64, chunk_count=5))
        db.commit()

    res = client.get("/libraries")
    assert res.status_code == 200
    assert res.json() == [{"library": "fastapi", "files": 2, "chunks": 15}]


def test_search_docs(client: TestClient, mock_indexer: MagicMock) -> None:
    mock_indexer.embed_texts.return_value = [[0.1, 0.2, 0.3]]
    mock_indexer.qdrant.query_points.return_value = SimpleNamespace(
        points=[
            SimpleNamespace(
                score=0.92,
                payload={
                    "library": "fastapi",
                    "relative_path": "docs/tutorial/first-steps.md",
                    "h1": "First Steps",
                    "h2": "Installation",
                    "h3": "",
                    "text": "pip install fastapi",
                },
            )
        ]
    )

    resp = client.post("/search", json={"query": "how to install fastapi", "library": "fastapi", "limit": 3})
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["library"] == "fastapi"
    assert data[0]["score"] == pytest.approx(0.92)
