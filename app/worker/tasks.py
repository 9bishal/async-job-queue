import time
import json
from datetime import datetime

from app.celery_app import celery_app
from app.db import SessionLocal, Job, JobStatus


def _cpu_burn(iters: int):
    # small CPU-bound loop so job duration is measurable, not instant
    x = 0
    for i in range(iters):
        x += i * i
    return x


@celery_app.task(name="app.worker.tasks.run_job", bind=True)
def run_job(self, job_id: str):
    db = SessionLocal()
    try:
        job = db.query(Job).filter(Job.id == job_id).first()
        if job is None:
            return  # job row missing — nothing to update

        payload = json.loads(job.payload or "{}")
        sleep_s = payload.get("sleep_s", 1.0)
        cpu_iters = payload.get("cpu_iters", 200_000)

        job.status = JobStatus.RUNNING
        job.started_at = datetime.utcnow()
        db.commit()

        time.sleep(sleep_s)
        _cpu_burn(cpu_iters)

        job.status = JobStatus.SUCCEEDED
        job.finished_at = datetime.utcnow()
        db.commit()

    except Exception as exc:
        job = db.query(Job).filter(Job.id == job_id).first()
        if job is not None:
            job.status = JobStatus.FAILED
            job.failure_reason = str(exc)
            job.finished_at = datetime.utcnow()
            db.commit()
        raise
    finally:
        db.close()
