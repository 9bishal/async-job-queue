import json
import random
from fastapi import FastAPI, HTTPException, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db import get_db, init_db, Job, JobStatus
from app.celery_app import celery_app
from app.worker.tasks import run_job

app = FastAPI(title="Async Job Queue")


@app.on_event("startup")
def on_startup():
    init_db()


class JobCreate(BaseModel):
    sleep_s: float | None = None
    cpu_iters: int | None = None


class JobOut(BaseModel):
    id: str
    status: str
    retry_count: int
    created_at: str | None
    started_at: str | None
    finished_at: str | None
    failure_reason: str | None

    @classmethod
    def from_job(cls, job: Job) -> "JobOut":
        return cls(
            id=job.id,
            status=job.status.value if hasattr(job.status, "value") else job.status,
            retry_count=job.retry_count,
            created_at=job.created_at.isoformat() if job.created_at else None,
            started_at=job.started_at.isoformat() if job.started_at else None,
            finished_at=job.finished_at.isoformat() if job.finished_at else None,
            failure_reason=job.failure_reason,
        )


@app.post("/jobs", response_model=JobOut, status_code=201)
def create_job(body: JobCreate, db: Session = Depends(get_db)):
    # randomized-but-bounded defaults so timing is measurable and realistic
    payload = {
        "sleep_s": body.sleep_s if body.sleep_s is not None else round(random.uniform(0.5, 2.0), 2),
        "cpu_iters": body.cpu_iters if body.cpu_iters is not None else random.randint(100_000, 400_000),
    }

    job = Job(status=JobStatus.QUEUED, payload=json.dumps(payload))
    db.add(job)
    db.commit()
    db.refresh(job)

    run_job.delay(job.id)  # broker is transport only — Postgres row above is the record of truth

    return JobOut.from_job(job)


@app.get("/jobs/{job_id}", response_model=JobOut)
def get_job(job_id: str, db: Session = Depends(get_db)):
    job = db.query(Job).filter(Job.id == job_id).first()
    if job is None:
        raise HTTPException(status_code=404, detail="job not found")
    return JobOut.from_job(job)


@app.get("/jobs")
def list_jobs(status: str | None = None, limit: int = 100, db: Session = Depends(get_db)):
    q = db.query(Job)
    if status:
        q = q.filter(Job.status == status)
    jobs = q.order_by(Job.created_at.desc()).limit(limit).all()
    return [JobOut.from_job(j) for j in jobs]


@app.get("/health")
def health():
    return {"status": "ok"}
