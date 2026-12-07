"""HTTP interface for the job feed."""

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Query, Request

from .feed import load, search
from .schema import JOB_DATASET_SCHEMA, JobResponse, JobSearchQuery

DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "jobs.json"


@asynccontextmanager
async def lifespan(app: FastAPI):
    jobs = load(DATA_PATH)
    JOB_DATASET_SCHEMA.validate_python(jobs)
    app.state.jobs = jobs
    yield


app = FastAPI(title="Beep Job Feed", lifespan=lifespan)


@app.get("/jobs", response_model=list[JobResponse])
def list_jobs(
    request: Request,
    filters: Annotated[JobSearchQuery, Query()],
) -> list[dict[str, str]]:
    """Search job listings by city, title, and fresher eligibility."""
    return search(
        request.app.state.jobs,
        city=filters.city,
        role_contains=filters.q,
        fresher_only=filters.fresher_only,
    )
