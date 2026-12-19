from fastapi import APIRouter, Depends
from qdrant_client.models import FieldCondition, Filter, MatchValue
from sqlalchemy import select

from context_vault.api.schemas import LibrarySummary, SearchHit, SearchRequest
from context_vault.config import settings
from context_vault.models import IndexedFile, SessionLocal
from context_vault.services.indexer import DocumentIndexer

router = APIRouter(tags=["docs"])


def get_indexer() -> DocumentIndexer:
    return DocumentIndexer()


@router.get("/libraries", response_model=list[LibrarySummary])
def list_libraries() -> list[LibrarySummary]:
    with SessionLocal() as db:
        rows = db.scalars(select(IndexedFile)).all()
        summary: dict[str, LibrarySummary] = {}
        for r in rows:
            item = summary.setdefault(r.library_name, LibrarySummary(library=r.library_name, files=0, chunks=0))
            item.files += 1
            item.chunks += r.chunk_count
        return list(summary.values())


@router.post("/search", response_model=list[SearchHit])
def search_docs(
    req: SearchRequest,
    indexer: DocumentIndexer = Depends(get_indexer),
) -> list[SearchHit]:
    indexer.ensure_collection()
    query_vector = indexer.embed_texts([req.query])[0]

    query_filter = None
    if req.library:
        query_filter = Filter(must=[FieldCondition(key="library", match=MatchValue(value=req.library))])

    hits = indexer.qdrant.query_points(
        collection_name=settings.qdrant_collection_name,
        query=query_vector,
        query_filter=query_filter,
        limit=req.limit,
    ).points

    return [
        SearchHit(
            score=hit.score,
            library=hit.payload.get("library", ""),
            relative_path=hit.payload.get("relative_path", ""),
            h1=hit.payload.get("h1", ""),
            h2=hit.payload.get("h2", ""),
            h3=hit.payload.get("h3", ""),
            text=hit.payload.get("text", ""),
        )
        for hit in hits
    ]
