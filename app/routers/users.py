from fastapi import APIRouter, HTTPException
from pymongo.errors import DuplicateKeyError
from app.database import users as users_collection
from app.pydantic_schemas.user import UserCreate
from app.security import hash_password

router = APIRouter(prefix="/api/v1/users", tags=["Users"])


@router.post("/register", status_code=201)
async def register_user(user: UserCreate):

    user_data = {
        "username": user.username,
        "password_hash": hash_password(user.password),
        "role": "user"
    }

    try:
        result = await users_collection.insert_one(user_data)

    except DuplicateKeyError:
        raise HTTPException(
            status_code=409,
            detail="Username already exists"
        )

    return {
        "id": str(result.inserted_id),
        "username": user.username,
        "role": "user"
    }