"""
Compute jobs-completed-per-minute and P95 completion time from a timeline CSV
produced by flood.py, plus the API's /jobs list for finished_at/created_at pairs.

Usage:
  python measure_throughput.py --api http://localhost:8000 --workers 4
"""
import argparse
import statistics
from datetime import datetime
import requests


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", default="http://localhost:8000")
    ap.add_argument("--workers", type=int, required=True, help="worker count for this run, for labeling output")
    args = ap.parse_args()

    jobs = requests.get(f"{args.api}/jobs", params={"status": "succeeded", "limit": 5000}).json()
    if not jobs:
        print("No succeeded jobs found.")
        return

    durations = []
    earliest_start = None
    latest_finish = None
    for j in jobs:
        if not (j["started_at"] and j["finished_at"]):
            continue
        start = datetime.fromisoformat(j["started_at"])
        finish = datetime.fromisoformat(j["finished_at"])
        durations.append((finish - start).total_seconds())
        earliest_start = start if earliest_start is None else min(earliest_start, start)
        latest_finish = finish if latest_finish is None else max(latest_finish, finish)

    total_minutes = (latest_finish - earliest_start).total_seconds() / 60
    jobs_per_min = len(jobs) / total_minutes if total_minutes > 0 else float("inf")
    p95 = statistics.quantiles(durations, n=100)[94] if len(durations) >= 20 else max(durations)

    print(f"workers={args.workers} completed={len(jobs)} jobs/min={jobs_per_min:.2f} p95_s={p95:.2f}")
    print("| {} | {:.2f} | {:.2f}s | |".format(args.workers, jobs_per_min, p95))


if __name__ == "__main__":
    main()
