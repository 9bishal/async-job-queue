import os
from celery import Celery

BROKER_URL = os.getenv("BROKER_URL", "amqp://guest:guest@rabbitmq:5672//")

# No result_backend: Postgres `jobs` table is the single source of truth for
# status. The broker is transport only. Never query Celery/AMQP for state.
celery_app = Celery("jobqueue", broker=BROKER_URL, include=["app.worker.tasks"])

celery_app.conf.update(
    task_acks_late=True,          # ack only after task finishes -> safe redelivery on worker crash
    worker_prefetch_multiplier=1, # avoid one worker hoarding jobs while others idle
    task_reject_on_worker_lost=True,
    broker_connection_retry_on_startup=True,
)
