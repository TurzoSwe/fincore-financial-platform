
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class NotificationResponse(BaseModel):
    id: uuid.UUID
    transaction_id: uuid.UUID
    notification_type: str
    title: str
    message: str
    delivery_status: str
    is_read: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class NotificationReadRequest(BaseModel):
    is_read: bool = True
