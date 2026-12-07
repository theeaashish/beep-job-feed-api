from pathlib import Path

import pytest

from jobfeed.feed import fresher_feed, load, search


def _job(
    job_id,
    *,
    title="Data Analyst",
    city="Pune",
    experience="0-2 yrs",
    posted_on="2026-11-12",
):
    return {
        "id": job_id,
        "company": "Acme Labs",
        "title": title,
        "city": city,
        "experience": experience,
        "posted_on": posted_on,
    }


@pytest.mark.parametrize(
    ("filters", "expected_ids"),
    [
        ({}, ["analyst-pune", "engineer-pune", "analyst-bengaluru"]),
        ({"city": "  pUnE  "}, ["analyst-pune", "engineer-pune"]),
        ({"city": " Bangalore "}, ["analyst-bengaluru"]),
        ({"role_contains": "  aNaLy  "}, ["analyst-pune", "analyst-bengaluru"]),
        ({"city": "Pune", "role_contains": "analyst"}, ["analyst-pune"]),
        (
            {"city": " \t", "role_contains": "  "},
            ["analyst-pune", "engineer-pune", "analyst-bengaluru"],
        ),
        ({"city": "Pun"}, []),
        ({"city": "Pune", "role_contains": "designer"}, []),
        (
            {"city": "Pune", "fresher_only": False},
            ["analyst-pune", "engineer-pune", "lead-pune"],
        ),
    ],
)
def test_search_filters(filters, expected_ids):
    jobs = [
        _job("analyst-pune", city="PUNE"),
        _job("engineer-pune", title="Data Engineer"),
        _job("analyst-bengaluru", city="Bengaluru"),
        _job("lead-pune", title="Engineering Lead", experience="5+ years"),
    ]

    assert [job["id"] for job in search(jobs, **filters)] == expected_ids


def test_filtering_keeps_first_eligible_duplicate_in_both_feeds():
    jobs = [
        _job("experienced", experience="3-5 years"),
        _job("first-eligible", city="pune", posted_on="2026-11-02"),
        _job("later-duplicate", title="DATA ANALYST", posted_on="2026-11-20"),
        _job("engineer", title="Data Engineer", posted_on="2026-11-15"),
    ]

    assert [job["id"] for job in search(jobs)] == ["engineer", "first-eligible"]
    assert [job["id"] for job in fresher_feed(jobs)] == ["first-eligible", "engineer"]


def test_search_sorts_dates_descending_and_keeps_input_order_for_ties():
    jobs = [
        _job("oldest", title="QA Analyst", posted_on="2026-10-28"),
        _job("first-tied", title="Data Engineer"),
        _job("second-tied", title="Data Analyst"),
        _job("newest", title="Business Analyst", posted_on="2026-11-30"),
    ]

    assert [job["id"] for job in search(jobs)] == [
        "newest",
        "first-tied",
        "second-tied",
        "oldest",
    ]


def test_search_normalizes_city_in_copies_without_mutating_input():
    jobs = [_job("analyst", city="  bangalore ")]
    original = [job.copy() for job in jobs]

    results = search(jobs, city="Bengaluru")

    assert results == [dict(original[0], city="Bengaluru")]
    results[0]["title"] = "Changed title"
    assert jobs == original


def test_search_matches_bundled_dataset_expectations():
    jobs = load(Path(__file__).resolve().parents[1] / "data" / "jobs.json")

    assert len(search(jobs)) == len(fresher_feed(jobs)) == 176
    assert [
        job["id"] for job in search(jobs, city="Pune", role_contains="analyst")
    ] == ["J156"]
