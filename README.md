# Async Job Queue System

> **Throughput vs worker count** — see `docs/scale-report.md` for the full table
> and chart. Baseline: 1 worker. Bottleneck identified at scale: TBD (Phase 2).

## What this is

A distributed task queue built to prove throughput scales with worker count
until a new bottleneck appears — and to handle failure/backpressure like a
production system, not just "it works."

Stack: **FastAPI** (enqueue/status API) → **RabbitMQ** (broker, transport
only) → **Celery workers** → **PostgreSQL** (source of truth for job state).
The queue never holds authoritative status — only Postgres does.

## Repo structure

```
/app
  api/main.py        → FastAPI enqueue + status endpoints
  worker/tasks.py     → Celery task definitions
  celery_app.py       → Celery app + broker config
  db.py               → SQLAlchemy models (Job) + session
/loadtest
  flood.py             → concurrent enqueue + queue-depth timeline logger
  measure_throughput.py → jobs/min + P95 from completed jobs
/docs
  architecture.md
  scale-report.md
docker-compose.yml
Dockerfile
```

## Run it

```bash
docker compose up --build -d
# API:      http://localhost:8000/docs
# Flower:   http://localhost:5555
# RabbitMQ: http://localhost:15672 (guest/guest)
```

## Phase 1 — single-worker baseline

```bash
docker compose up --scale worker=1 -d
python loadtest/flood.py --n 200 --concurrency 20 --out docs/timeline-1worker.csv
```

Expected/documented result: queue depth grows unboundedly under sustained
burst load with a single worker. This is the deliberate v1 failure mode — see
`docs/scale-report.md`. It is not hidden or worked around until Phase 2/4.

## Phase 2 — horizontal scaling (in progress)

```bash
docker compose up --scale worker=N -d   # N = 1, 2, 4, 8
python loadtest/flood.py --n 500 --concurrency 50
python loadtest/measure_throughput.py --workers N
```

## Phase 3 — retry / dead-letter (not yet built)

## Phase 4 — backpressure (not yet built)

Production-aware detail: once queue depth exceeds a configured threshold,
`POST /jobs` will return `429` instead of accepting jobs unboundedly. This is
the detail that separates a toy queue from a production one — most portfolio
projects skip it.

## No auth — out of scope.
