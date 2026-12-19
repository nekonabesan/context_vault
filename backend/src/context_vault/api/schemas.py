from datetime import datetime
from pydantic import BaseModel, Field


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1)
    library: str | None = None
    limit: int = Field(default=5, ge=1, le=50)


class SearchHit(BaseModel):
    score: float
    library: str
    relative_path: str
    h1: str
    h2: str
    h3: str
    text: str


class SyncResponse(BaseModel):
    queued_libraries: list[str]


class JobOut(BaseModel):
    id: int
    library_name: str
    status: str
    files_processed: int
    files_deleted: int
    chunks_upserted: int
    error_message: str | None
    started_at: datetime
    finished_at: datetime | None


class LibrarySummary(BaseModel):
    library: str
    files: int
    chunks: int
