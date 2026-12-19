from pydantic import BaseModel, Field


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1)
    library: str | None = None
    limit: int = Field(..., ge=1)


class SearchHit(BaseModel):
    score: float
    library: str
    relative_path: str
    h1: str
    h2: str
    h3: str
    text: str


class LibrarySummary(BaseModel):
    library: str
    files: int
    chunks: int
