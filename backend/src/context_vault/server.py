from fastapi import FastAPI
from context_vault.config import settings, setup_logging
from context_vault.router import docs, sync

setup_logging(log_dir=settings.log_dir)

app = FastAPI(title="context_vault Backend API", version="0.1.0")
app.include_router(sync.router)
app.include_router(docs.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
