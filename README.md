# Beep Job Feed

A Python search API for 325 fictional job posts in `data/jobs.json`.

## Run locally

Use Python 3.12 or newer and [uv](https://docs.astral.sh/uv/). Set up the environment and start the server from the repository root.

```sh
uv sync --locked
uv run --locked uvicorn jobfeed.api:app --reload
```

Open [Swagger UI](http://127.0.0.1:8000/docs) to try the API, or send a request from the terminal.

```sh
curl 'http://127.0.0.1:8000/jobs?city=Pune&q=analyst'
```

## Search jobs

`GET /jobs` returns a JSON array of fresher jobs by default. The filters combine with AND and blank city and title filters are ignored.

| Parameter | Default | Behavior |
| --- | --- | --- |
| `city` | Omitted | Exact, case-insensitive city match with aliases such as `Bangalore` → `Bengaluru`. Up to 100 characters. |
| `q` | Omitted | Case-insensitive substring of the job title. Up to 200 characters. |
| `fresher_only` | `true` | Limit to jobs that accept zero or one year of experience. Use `false` to include other jobs. |

Try `/jobs?city=Pune`, `/jobs?q=analyst`, or `/jobs?fresher_only=false`. No matches return `200` with `[]`. Text filters are checked before trimming whitespace. Oversized filters and invalid booleans return `422`.

## Run tests

```sh
uv run --locked python -m pytest -q
```

## Design and deployment

FastAPI loads the bundled JSON once per server process and delegates each request to `search()` in `jobfeed/feed.py`. Filtering comes before deduplication so an experienced listing cannot hide an eligible duplicate. The first eligible record represents each duplicate group. Results are sorted by `posted_on` newest first, with ties in input order.

The dataset is static and read-only, so updates require a restart. Startup checks every job for required fields, nonblank IDs, titles, and company names, valid `YYYY-MM-DD` dates, and valid HTTP or HTTPS URLs. An invalid record stops startup and the validation error identifies its index and field. Deploy from a checkout that includes `data/jobs.json`.

### Vercel

Import the GitHub repository into [Vercel](https://vercel.com/new), keep the project root at the repository root, and use the FastAPI framework preset. The entry point `jobfeed.api:app` is configured in `pyproject.toml`. Keep `uv.lock` and `data/jobs.json` in the repository.

After deploying, confirm that `/docs` opens without signing in, `/jobs` returns 176 records, and `/jobs?city=Pune&q=analyst` returns `J156` for the bundled dataset.

### Uvicorn

```sh
uv sync --locked --no-dev
uv run --locked --no-dev uvicorn jobfeed.api:app --host 0.0.0.0 --port "${PORT:-8000}"
```
