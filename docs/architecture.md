# Architecture

## Flow

```
client -> FastAPI POST /jobs
            |-> INSERT job row (status=queued) in Postgres   [source of truth]
            |-> run_job.delay(job_id)  -> RabbitMQ            [transport only]

Celery worker (N replicas)
    consumes task from RabbitMQ
    -> UPDATE job row (status=running, started_at)
    -> simulate work: sleep(sleep_s) + cpu_burn(cpu_iters)
    -> UPDATE job row (status=succeeded|failed, finished_at)

client -> FastAPI GET /jobs/{id}  -> SELECT from Postgres only
                                     (never trust queue depth for status)
```

## Data model — `jobs` table

| column | type | notes |
|---|---|---|
| id | uuid (str) | primary key |
| status | enum | queued / running / succeeded / failed / dead_letter |
| retry_count | int | incremented on each retry (Phase 3) |
| max_retries | int | configurable, default 3 |
| payload | json (text) | sleep_s, cpu_iters |
| failure_reason | text | last error message |
| retry_history | json (text) | list of {attempt, error, ts} — Phase 3 |
| created_at / started_at / finished_at | timestamp | |

## Why Postgres is authoritative, not the broker

RabbitMQ/Celery result backend is disabled on purpose. Queue depth and
message state are ephemeral and don't survive broker restarts reliably in a
way you'd want to bet a status page on. Postgres gives durable, queryable,
joinable state — and it's the same store the dead-letter table (Phase 3) and
backpressure check (Phase 4) will read from.

## Scaling knobs

- `docker compose up --scale worker=N` — horizontal worker scaling
- `worker_prefetch_multiplier=1` + `task_acks_late=True` — prevents one
  worker from hoarding jobs while siblings idle, and ensures a crashed worker
  doesn't lose in-flight jobs
- Expected bottleneck at scale: Postgres write contention on the `jobs` table
  (every status transition is a write) or RabbitMQ itself under very high
  enqueue rates. Confirmed/named in `scale-report.md` once Phase 2 is run.
