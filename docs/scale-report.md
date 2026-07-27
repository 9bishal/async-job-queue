# Scale Report

## Phase 1 — single-worker baseline

Run: `docker compose up --scale worker=1 -d` then
`python loadtest/flood.py --n 200 --concurrency 20 --out docs/timeline-1worker.csv`

**Documented failure mode:** with exactly 1 worker, a burst of concurrent
enqueues causes `queue_depth` (queued + running) to climb steadily rather than
draining, because jobs arrive faster than one worker can retire them at
~1 job / (0.5-2s sleep + cpu_iters cost). Paste the `timeline-1worker.csv`
queue-depth-over-time values (or a plotted chart) here once run:

```
elapsed_s | queue_depth
...       | ...
```

This is the deliberate v1 baseline — not something to fix here. Phase 2 fixes
it by adding workers; Phase 4 fixes the case where even that isn't enough.

## Phase 2 — throughput vs worker count

| Workers | Jobs/min | P95 job completion time | Notes |
|---|---|---|---|
| 1 | | | baseline |
| 2 | | | |
| 4 | | | |
| 8 | | | bottleneck identified: TBD |

Run per worker count:
```bash
docker compose up --scale worker=N -d
python loadtest/flood.py --n 500 --concurrency 50
python loadtest/measure_throughput.py --workers N
```

Fill the table from `measure_throughput.py` output, then name the bottleneck
where scaling flattens (expected: Postgres write contention on the `jobs`
table, or RabbitMQ connection/channel limits at very high enqueue rates).
