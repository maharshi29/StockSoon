import os

from celery import Celery

from .jobs import execute

app = Celery("stocksoon", broker=os.getenv("REDIS_URL", "redis://127.0.0.1:6379/0"))
app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    broker_connection_retry_on_startup=True,
    task_publish_retry_policy={"max_retries": 2},
    worker_prefetch_multiplier=1,
)
run = app.task(name="stocksoon.train")(execute)
