"""
Flood the queue with jobs and log queue depth over time.

Usage:
  python flood.py --n 200 --concurrency 20 --api http://localhost:8000
"""
import argparse
import time
import csv
import requests
from concurrent.futures import ThreadPoolExecutor


def enqueue_one(api: str):
    r = requests.post(f"{api}/jobs", json={})
    r.raise_for_status()
    return r.json()["id"]


def poll_status(api: str, job_ids: list[str], interval_s: float, duration_s: float, out_csv: str):
    """Poll aggregate status counts on an interval and write a CSV timeline.
    This is what backs the queue-depth-over-time chart in scale-report.md.
    """
    start = time.time()
    rows = []
    while time.time() - start < duration_s:
        counts = {"queued": 0, "running": 0, "succeeded": 0, "failed": 0}
        for jid in job_ids:
            try:
                r = requests.get(f"{api}/jobs/{jid}", timeout=5)
                status = r.json().get("status", "unknown")
                counts[status] = counts.get(status, 0) + 1
            except Exception:
                pass
        elapsed = round(time.time() - start, 1)
        row = {"elapsed_s": elapsed, **counts, "queue_depth": counts["queued"] + counts["running"]}
        rows.append(row)
        print(row)
        if counts["queued"] == 0 and counts["running"] == 0:
            break
        time.sleep(interval_s)

    with open(out_csv, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote timeline to {out_csv}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=200, help="number of jobs to enqueue")
    ap.add_argument("--concurrency", type=int, default=20, help="parallel enqueue requests")
    ap.add_argument("--api", default="http://localhost:8000")
    ap.add_argument("--poll-interval", type=float, default=2.0)
    ap.add_argument("--poll-duration", type=float, default=600.0)
    ap.add_argument("--out", default="timeline.csv")
    args = ap.parse_args()

    t0 = time.time()
    with ThreadPoolExecutor(max_workers=args.concurrency) as ex:
        job_ids = list(ex.map(lambda _: enqueue_one(args.api), range(args.n)))
    enqueue_time = time.time() - t0
    print(f"Enqueued {args.n} jobs in {enqueue_time:.2f}s")

    poll_status(args.api, job_ids, args.poll_interval, args.poll_duration, args.out)


if __name__ == "__main__":
    main()
