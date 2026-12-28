
from fastapi import APIRouter

from app.api.v1.endpoints import (
    auth,
    users,
    wallets,
    transactions,
    notification,
)

api_router = APIRouter()

api_router.include_router(users.router)
api_router.include_router(auth.router)
api_router.include_router(wallets.router)
api_router.include_router(transactions.router)
api_router.include_router(notification.router)
