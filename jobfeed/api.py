"""HTTP interface for the job feed."""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request

from .feed import load, search

DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "jobs.json"


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.jobs = load(DATA_PATH)
    yield


app = FastAPI(title="Beep Job Feed", lifespan=lifespan)


@app.get("/jobs")
def list_jobs(
    request: Request,
    city: str | None = None,
    q: str | None = None,
    fresher_only: bool = True,
) -> list[dict[str, str]]:
    """Search job listings by city, title, and fresher eligibility."""
    return search(request.app.state.jobs, city=city, role_contains=q, fresher_only=fresher_only)
