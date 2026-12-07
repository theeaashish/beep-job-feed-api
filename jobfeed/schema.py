"""Validation models for the job search API."""

from datetime import date

from pydantic import AnyHttpUrl, BaseModel, Field, TypeAdapter, field_validator


class JobSearchQuery(BaseModel):
    city: str | None = Field(default=None, max_length=100)
    q: str | None = Field(default=None, max_length=200)
    fresher_only: bool = True


class JobResponse(BaseModel):
    id: str
    company: str
    title: str
    city: str
    experience: str
    posted_on: date
    url: AnyHttpUrl = Field(strict=True)

    @field_validator("id", "title", "company")
    @classmethod
    def reject_blank_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Must contain a non-whitespace character")
        return value

    @field_validator("posted_on", mode="before")
    @classmethod
    def parse_posted_on(cls, value: object) -> date:
        if isinstance(value, str):
            posting_date = date.fromisoformat(value)
            if posting_date.isoformat() == value:
                return posting_date
        raise ValueError("Posting date must use YYYY-MM-DD format")


JOB_DATASET_SCHEMA = TypeAdapter(list[JobResponse])
