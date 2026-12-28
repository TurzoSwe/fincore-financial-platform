
from datetime import datetime, timezone

from app.core.celery_app import celery_app


@celery_app.task(name="app.tasks.health_tasks.ping")
def ping():
    return {
        "status": "success",
        "message": "FinCore background worker is running.",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
