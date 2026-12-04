from datetime import datetime, timedelta, timezone

import jwt
from bson import ObjectId
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash

from app.database import settings, users as users_collection

password_hasher = PasswordHash.recommended()
bearer_scheme = HTTPBearer(auto_error=False)


def hash_password(password: str):
    return password_hasher.hash(password)


def verify_password(password: str, hashed_password: str):
    return password_hasher.verify(password, hashed_password)


def create_access_token(user_id: str, username: str, role: str) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "username": username,
        "role": role,
        "iat": now,
        "exp": now + timedelta(minutes=settings.jwt_expire_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict:
    try:
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
    except jwt.InvalidTokenError:  # includes ExpiredSignatureError
        payload = None
    if not payload or not ObjectId.is_valid(payload.get("sub")):
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    return payload


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict:
    if credentials is None:
        raise HTTPException(status_code=401, detail="Not authenticated")

    payload = decode_access_token(credentials.credentials)
    user = await users_collection.find_one({"_id": ObjectId(payload["sub"])})
    if user is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token")

    return {"id": str(user["_id"]), "username": user["username"], "role": user["role"]}


async def require_admin(current_user: dict = Depends(get_current_user)) -> dict:
    if current_user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Admin privileges required")
    return current_user


def check_owner_or_admin(owner_id: str, current_user: dict, allow_admin: bool = True) -> None:
    if current_user["id"] == str(owner_id):
        return
    if allow_admin and current_user["role"] == "admin":
        return
    raise HTTPException(status_code=403, detail="Not allowed to modify this resource")
