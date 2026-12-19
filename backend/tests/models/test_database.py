import pytest
from sqlalchemy.exc import IntegrityError
from context_vault.models import IndexedFile, SyncJob


def test_sync_job_defaults(db_session_factory) -> None:
    with db_session_factory() as db:
        job = SyncJob(library_name="fastapi")
        db.add(job)
        db.commit()
        db.refresh(job)

        assert job.status == "RUNNING"
        assert job.files_processed == 0
        assert job.started_at is not None


def test_indexed_file_unique_constraint(db_session_factory) -> None:
    with db_session_factory() as db:
        db.add(IndexedFile(library_name="fastapi", relative_path="docs/index.md", sha256="a" * 64))
        db.commit()

        db.add(IndexedFile(library_name="fastapi", relative_path="docs/index.md", sha256="b" * 64))
        with pytest.raises(IntegrityError):
            db.commit()
