"""Tiny job feed for freshers. Read data/jobs.json, clean it, and filter it."""

import json
import re
from os import PathLike

CITY_ALIASES = {
    "bangalore": "Bengaluru",
    "gurgaon": "Gurugram",
    "delhi": "New Delhi",
    "navi mumbai": "Mumbai",
}


def load(path: str | PathLike[str] = "data/jobs.json"):
    with open(path) as f:
        return json.load(f)


def normalize_city(city: str) -> str:
    c = city.strip()
    return CITY_ALIASES.get(c.casefold(), c.title())


def min_years(experience):
    """Smallest number of years a post accepts. 'Fresher'/'Internship' = 0."""
    e = experience.lower()
    if "fresher" in e or "intern" in e:
        return 0
    nums = re.findall(r"\d+", e)
    return min(map(int, nums), default=None)


def is_fresher(job):
    """A post is for freshers if it accepts 0 or 1 years."""
    y = min_years(job["experience"])
    return y is not None and y <= 1


def dedupe(jobs):
    """Remove the same post listed twice (same company + title + city)."""
    seen = set()
    unique_jobs = []

    for job in jobs:
        key = (
            job["company"].strip().casefold(),
            job["title"].strip().casefold(),
            normalize_city(job["city"]).casefold(),
        )
        if key in seen:
            continue

        seen.add(key)
        unique_jobs.append(job)

    return unique_jobs


def _normalized_unique_jobs(jobs):
    return [dict(job, city=normalize_city(job["city"])) for job in dedupe(jobs)]


def fresher_feed(jobs):
    return _normalized_unique_jobs(job for job in jobs if is_fresher(job))


def search(jobs, city=None, role_contains=None, fresher_only=True):
    """Return unique matching jobs newest first, keeping the first eligible duplicate."""
    city_key = normalize_city(city or "").casefold()
    role_query = (role_contains or "").strip().casefold()

    matches = (
        job
        for job in jobs
        if (not fresher_only or is_fresher(job))
        and (not city_key or normalize_city(job["city"]).casefold() == city_key)
        and (not role_query or role_query in job["title"].casefold())
    )

    results = _normalized_unique_jobs(matches)
    results.sort(key=lambda job: job["posted_on"], reverse=True)
    return results
