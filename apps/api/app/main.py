"""FastAPI application entrypoint for SBR.

Owns app creation and top-level system routes (/health);
must not contain domain scraping or outreach logic.
"""

from fastapi import FastAPI

app = FastAPI(title="SBR API", version="0.1.0")


@app.get("/health")
def health() -> dict[str, str]:
    """Return service health status."""
    return {"status": "ok"}
