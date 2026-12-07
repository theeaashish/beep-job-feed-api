from itertools import pairwise

import pytest
from fastapi.testclient import TestClient

from jobfeed import api
from jobfeed.feed import is_fresher, load


@pytest.fixture
def client():
    with TestClient(api.app) as test_client:
        yield test_client


def test_default_feed(client):
    response = client.get("/jobs")

    assert response.status_code == 200
    jobs = response.json()
    identities = {
        (job["company"].casefold(), job["title"].casefold(), job["city"]) for job in jobs
    }
    assert len(jobs) == len(identities) == 176
    assert all(is_fresher(job) for job in jobs)
    assert set(jobs[0]) == {"id", "company", "title", "city", "experience", "posted_on", "url"}


def test_city_filter(client):
    response = client.get("/jobs", params={"city": " pUnE "})

    assert response.status_code == 200
    assert {job["city"] for job in response.json()} == {"Pune"}


def test_title_filter_is_case_insensitive(client):
    response = client.get("/jobs", params={"q": " aNaLySt "})

    assert response.status_code == 200
    jobs = response.json()
    assert jobs
    assert all("analyst" in job["title"].casefold() for job in jobs)


def test_combined_city_and_title_filters(client):
    response = client.get("/jobs?city=Pune&q=analyst")

    assert response.status_code == 200
    assert [job["id"] for job in response.json()] == ["J156"]


def test_city_alias_matches_canonical_city(client):
    alias = client.get("/jobs", params={"city": "Bangalore"})
    canonical = client.get("/jobs", params={"city": "Bengaluru"})

    assert alias.status_code == canonical.status_code == 200
    assert alias.json() == canonical.json()
    assert {job["city"] for job in alias.json()} == {"Bengaluru"}


def test_blank_filters_match_default_feed(client):
    response = client.get("/jobs", params={"city": " ", "q": " \t"})

    assert response.status_code == 200
    assert response.json() == client.get("/jobs").json()


def test_fresher_only_false_includes_experienced_jobs(client):
    response = client.get("/jobs?fresher_only=false")

    assert response.status_code == 200
    jobs = response.json()
    assert any(is_fresher(job) for job in jobs)
    assert any(not is_fresher(job) for job in jobs)


def test_empty_results_return_success(client):
    response = client.get("/jobs", params={"city": "Atlantis"})

    assert response.status_code == 200
    assert response.json() == []


def test_invalid_boolean_uses_fastapi_validation(client):
    response = client.get("/jobs?fresher_only=maybe")

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["query", "fresher_only"]


def test_results_are_newest_first_with_stable_date_ties(client):
    response = client.get("/jobs")

    assert response.status_code == 200
    source_positions = {job["id"]: index for index, job in enumerate(load(api.DATA_PATH))}
    for earlier, later in pairwise(response.json()):
        assert earlier["posted_on"] >= later["posted_on"]
        if earlier["posted_on"] == later["posted_on"]:
            assert source_positions[earlier["id"]] < source_positions[later["id"]]


def test_lifespan_loads_dataset_once_from_another_working_directory(monkeypatch, tmp_path):
    loaded_paths = []

    def record_load(path):
        loaded_paths.append(path)
        return load(path)

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(api, "load", record_load)

    with TestClient(api.app) as client:
        assert loaded_paths == [api.DATA_PATH]
        assert client.get("/jobs").status_code == 200
        assert client.get("/jobs?q=analyst").status_code == 200

    assert loaded_paths == [api.DATA_PATH]


def test_missing_dataset_fails_startup(monkeypatch, tmp_path):
    monkeypatch.setattr(api, "DATA_PATH", tmp_path / "missing.json")

    with pytest.raises(FileNotFoundError), TestClient(api.app):
        pass
