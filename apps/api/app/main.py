"""FastAPI application entrypoint for SBR.

Owns app creation and router registration (/health, /queries);
must not contain domain scraping or outreach logic.
"""

from fastapi import FastAPI

from app.filters.requirements import router as queries_router

app = FastAPI(title="SBR API", version="0.1.0")
app.include_router(queries_router)


@app.get("/health")
def health() -> dict[str, str]:
    """Return service health status."""
    return {"status": "ok"}
