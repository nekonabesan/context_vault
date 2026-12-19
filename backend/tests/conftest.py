from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from context_vault.models import Base
from context_vault.models import session as session_module
from context_vault.router import docs as docs_router
from context_vault.router import sync as sync_router
from context_vault.server import app
from context_vault.services import indexer as indexer_module


@pytest.fixture()
def db_session_factory(monkeypatch: pytest.MonkeyPatch):
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    monkeypatch.setattr(session_module, "SessionLocal", TestingSessionLocal)
    monkeypatch.setattr(indexer_module, "SessionLocal", TestingSessionLocal)
    monkeypatch.setattr(sync_router, "SessionLocal", TestingSessionLocal)
    monkeypatch.setattr(docs_router, "SessionLocal", TestingSessionLocal)

    yield TestingSessionLocal
    Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def mock_qdrant(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    qdrant = MagicMock()
    qdrant.get_collections.return_value = SimpleNamespace(collections=[])
    monkeypatch.setattr(indexer_module, "QdrantClient", lambda **_kwargs: qdrant)
    return qdrant


@pytest.fixture()
def mock_indexer(mock_qdrant: MagicMock) -> MagicMock:
    idx = MagicMock(spec=indexer_module.DocumentIndexer)
    idx.qdrant = mock_qdrant
    return idx


@pytest.fixture()
def client(db_session_factory, mock_indexer: MagicMock) -> TestClient:
    app.dependency_overrides[docs_router.get_indexer] = lambda: mock_indexer
    app.dependency_overrides[sync_router.get_indexer] = lambda: mock_indexer
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
