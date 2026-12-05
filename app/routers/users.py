from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from app.rate_limiter import check_login_rate_limit
from pymongo.errors import DuplicateKeyError
from app.database import users as users_collection
from app.pydantic_schemas.user import UserCreate, UserLogin
from app.security import create_access_token, get_current_user, hash_password, verify_password

router = APIRouter(prefix="/api/v1/users", tags=["Users"])


@router.post("/register", status_code=201)
async def register_user(user: UserCreate):

    user_data = {
        "username": user.username,
        # Argon2 takes ~20 ms of CPU, so run it in a thread instead of blocking other requests
        "password_hash": await run_in_threadpool(hash_password, user.password),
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

@router.post("/login")
async def login_user(credentials: UserLogin, request: Request):

    client_ip = request.client.host if request.client else "unknown"
    check_login_rate_limit(client_ip)

    user = await users_collection.find_one({"username": credentials.username})

    if user is None or not await run_in_threadpool(verify_password, credentials.password, user["password_hash"]):
        raise HTTPException(
            status_code=401,
            detail="Invalid username or password"
        )

    return {
        "access_token": create_access_token(str(user["_id"]), user["username"], user["role"]),
        "token_type": "bearer"
    }


@router.get("/me")
async def get_me(current_user: dict = Depends(get_current_user)):
    return current_user
