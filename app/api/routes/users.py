from fastapi import APIRouter, HTTPException

from app.schemas.user import UserCreate, UserUpdate
from app.services import user_service


router = APIRouter(
    prefix="/users",
    tags=["Users"]
)


@router.post("/", status_code=201)
def create_user(user: UserCreate):
    new_user = user_service.create_user(user)

    return {
        "message": "User created",
        "user": new_user
    }


@router.get("/")
def get_users(limit: int = 10):
    users = user_service.get_users(limit)

    return {
        "users": users
    }


@router.get("/{user_id}")
def get_user(user_id: int):
    user = user_service.get_user(user_id)

    if user is None:
        raise HTTPException(
            status_code=404,
            detail="User not found"
        )

    return user


@router.patch("/{user_id}")
def update_user(
    user_id: int,
    user_update: UserUpdate
):
    user = user_service.update_user(
        user_id,
        user_update
    )

    if user is None:
        raise HTTPException(
            status_code=404,
            detail="User not found"
        )

    return {
        "message": "User updated",
        "user": user
    }


@router.delete("/{user_id}")
def delete_user(user_id: int):
    user = user_service.delete_user(user_id)

    if user is None:
        raise HTTPException(
            status_code=404,
            detail="User not found"
        )

    return {
        "message": "User deleted",
        "user": user
    }