import json
from itertools import pairwise

import pytest
from fastapi.exceptions import ResponseValidationError
from fastapi.testclient import TestClient
from pydantic import ValidationError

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


@pytest.mark.parametrize(("parameter", "limit"), [("city", 100), ("q", 200)])
def test_text_filter_length_limit(client, parameter, limit):
    at_limit = client.get("/jobs", params={parameter: "x" * limit})
    over_limit = client.get("/jobs", params={parameter: "x" * (limit + 1)})

    assert at_limit.status_code == 200
    assert at_limit.json() == []
    assert over_limit.status_code == 422
    error = over_limit.json()["detail"][0]
    assert error["loc"] == ["query", parameter]
    assert error["type"] == "string_too_long"


def test_oversized_whitespace_filter_is_rejected(client):
    response = client.get("/jobs", params={"q": " " * 201})

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["query", "q"]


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


@pytest.mark.parametrize("value", ["maybe", ""])
def test_invalid_boolean_uses_fastapi_validation(client, value):
    response = client.get("/jobs", params={"fresher_only": value})

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["query", "fresher_only"]


def test_openapi_declares_job_response_schema(client):
    openapi = client.get("/openapi.json").json()
    endpoint = openapi["paths"]["/jobs"]["get"]
    response_schema = endpoint["responses"]["200"]["content"]["application/json"]["schema"]
    job_schema = openapi["components"]["schemas"]["JobResponse"]

    assert {parameter["name"] for parameter in endpoint["parameters"]} == {
        "city",
        "q",
        "fresher_only",
    }
    assert response_schema["type"] == "array"
    assert response_schema["items"]["$ref"] == "#/components/schemas/JobResponse"
    assert job_schema["properties"]["posted_on"]["format"] == "date"
    assert job_schema["properties"]["url"]["format"] == "uri"


def test_response_model_rejects_an_invalid_posting_date(client, monkeypatch):
    malformed_job = dict(load(api.DATA_PATH)[0], posted_on="2026-02-30")
    monkeypatch.setattr(api, "search", lambda *args, **kwargs: [malformed_job])

    with pytest.raises(ResponseValidationError) as error:
        client.get("/jobs")

    assert error.value.errors()[0]["loc"] == ("response", 0, "posted_on")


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


def test_empty_dataset_returns_empty_feed(monkeypatch, tmp_path):
    path = tmp_path / "jobs.json"
    path.write_text("[]", encoding="utf-8")
    monkeypatch.setattr(api, "DATA_PATH", path)

    with TestClient(api.app) as client:
        response = client.get("/jobs")

    assert response.status_code == 200
    assert response.json() == []


def test_malformed_json_fails_startup(monkeypatch, tmp_path):
    path = tmp_path / "jobs.json"
    path.write_text("[", encoding="utf-8")
    monkeypatch.setattr(api, "DATA_PATH", path)

    with pytest.raises(json.JSONDecodeError), TestClient(api.app):
        pass


@pytest.mark.parametrize(
    ("dataset", "error_location"),
    [
        ({"jobs": []}, ()),
        ([None], (0,)),
        ([{"id": "incomplete"}], (0, "company")),
    ],
)
def test_invalid_dataset_structure_fails_startup(monkeypatch, tmp_path, dataset, error_location):
    path = tmp_path / "jobs.json"
    path.write_text(json.dumps(dataset), encoding="utf-8")
    monkeypatch.setattr(api, "DATA_PATH", path)

    with pytest.raises(ValidationError) as error, TestClient(api.app):
        pass

    assert error_location in [detail["loc"] for detail in error.value.errors()]


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("id", ""),
        ("id", " \t\n"),
        ("title", ""),
        ("title", " \t\n"),
        ("company", ""),
        ("company", " \t\n"),
        ("posted_on", "2026-02-30"),
        ("posted_on", "2026-11-22T00:00:00"),
        ("posted_on", 1795305600),
        ("url", "not-a-url"),
        ("url", "ftp://jobs.example.com/1"),
        ("url", "https:/jobs.example.com/1"),
    ],
)
def test_invalid_dataset_field_fails_startup_even_if_job_is_filtered_out(
    monkeypatch, tmp_path, field, value
):
    job = load(api.DATA_PATH)[0]
    invalid_job = dict(job, id="invalid", experience="5+ years")
    invalid_job[field] = value
    path = tmp_path / "jobs.json"
    path.write_text(json.dumps([job, invalid_job]), encoding="utf-8")
    monkeypatch.setattr(api, "DATA_PATH", path)

    with pytest.raises(ValidationError) as error, TestClient(api.app):
        pass

    assert error.value.errors()[0]["loc"] == (1, field)
