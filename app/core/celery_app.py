from celery import Celery
from celery.signals import setup_logging

from app.core.config import settings
from app.core.logging import setup_logging as setup_json_logging


celery_app = Celery(
    "fincore",
    broker=settings.REDIS_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=[
        "app.tasks.health_tasks",
        "app.tasks.notification_tasks",
    ],
)


@setup_logging.connect
def configure_celery_logging(**kwargs):
    setup_json_logging()


celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_ignore_result=False,
    result_expires=3600,
    broker_connection_retry_on_startup=True,
)
