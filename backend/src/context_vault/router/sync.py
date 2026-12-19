from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from loguru import logger
from sqlalchemy import desc, select

from context_vault.api.schemas import JobOut, SyncResponse
from context_vault.models import SessionLocal, SyncJob
from context_vault.services.indexer import DocumentIndexer

router = APIRouter(tags=["sync"])


def get_indexer() -> DocumentIndexer:
    return DocumentIndexer()


@router.post("/sync", response_model=SyncResponse)
def trigger_sync(
    background_tasks: BackgroundTasks,
    library: str | None = None,
    indexer: DocumentIndexer = Depends(get_indexer),
) -> SyncResponse:
    sources = indexer.load_sources()
    if library:
        sources = [s for s in sources if s.name == library]
        if not sources:
            raise HTTPException(status_code=404, detail=f"Library '{library}' not found in sources.yaml")

    for src in sources:
        logger.info("Queueing sync task for library: {}", src.name)
        background_tasks.add_task(indexer.sync_source, src)

    return SyncResponse(queued_libraries=[s.name for s in sources])


@router.get("/jobs", response_model=list[JobOut])
def list_jobs(limit: int = 20) -> list[JobOut]:
    with SessionLocal() as db:
        jobs = db.scalars(select(SyncJob).order_by(desc(SyncJob.id)).limit(limit)).all()
        return [
            JobOut(
                id=j.id,
                library_name=j.library_name,
                status=j.status,
                files_processed=j.files_processed,
                files_deleted=j.files_deleted,
                chunks_upserted=j.chunks_upserted,
                error_message=j.error_message,
                started_at=j.started_at,
                finished_at=j.finished_at,
            )
            for j in jobs
        ]
