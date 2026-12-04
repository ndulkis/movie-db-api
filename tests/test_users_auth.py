from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi import HTTPException

from app.database import settings
from app.security import check_owner_or_admin
from tests.conftest import auth_headers

REGISTER = "/api/v1/users/register"
LOGIN = "/api/v1/users/login"
ME = "/api/v1/users/me"


async def test_health_check(async_client):
    r = await async_client.get("/")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


async def test_register_success(async_client):
    r = await async_client.post(REGISTER, json={"username": "alice", "password": "password123"})
    assert r.status_code == 201
    body = r.json()
    assert body["id"] and body["username"] == "alice" and body["role"] == "user"
    assert "password" not in body and "password_hash" not in body


async def test_register_duplicate(async_client):
    payload = {"username": "alice", "password": "password123"}
    await async_client.post(REGISTER, json=payload)
    r = await async_client.post(REGISTER, json=payload)
    assert r.status_code == 409


@pytest.mark.parametrize("payload", [
    {"username": "ab", "password": "password123"},
    {"username": "alice", "password": "short"},
])
async def test_register_validation(async_client, payload):
    assert (await async_client.post(REGISTER, json=payload)).status_code == 422


async def test_login_success(async_client, user_token):
    r = await async_client.post(LOGIN, json={"username": "regular", "password": "userpass123"})
    assert r.status_code == 200
    assert r.json()["access_token"] and r.json()["token_type"] == "bearer"


@pytest.mark.parametrize("payload", [
    {"username": "regular", "password": "wrongpass123"},
    {"username": "nobody", "password": "userpass123"},
])
async def test_login_invalid(async_client, user_token, payload):
    r = await async_client.post(LOGIN, json=payload)
    assert r.status_code == 401
    assert r.json() == {"detail": "Invalid username or password"}


async def test_me_success(async_client, user_token):
    r = await async_client.get(ME, headers=auth_headers(user_token))
    assert r.status_code == 200
    body = r.json()
    assert body["username"] == "regular" and body["role"] == "user" and body["id"]


def expired_token(sub):
    past = datetime.now(timezone.utc) - timedelta(hours=1)
    return jwt.encode({"sub": sub, "iat": past, "exp": past}, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


async def test_me_unauthorized(async_client, user_token):
    sub = jwt.decode(user_token, options={"verify_signature": False})["sub"]
    tampered = jwt.encode({"sub": sub, "role": "admin"}, "wrong-key-that-is-at-least-32-bytes-long", algorithm="HS256")
    for headers in [
        {},
        {"Authorization": "NotBearer abc"},
        auth_headers("not.a.jwt"),
        auth_headers(tampered),
        auth_headers(expired_token(sub)),
    ]:
        assert (await async_client.get(ME, headers=headers)).status_code == 401, headers


def test_check_owner_or_admin():
    owner = {"id": "u1", "role": "user"}
    other = {"id": "u2", "role": "user"}
    admin = {"id": "a1", "role": "admin"}

    check_owner_or_admin("u1", owner)
    check_owner_or_admin("u1", admin, allow_admin=True)
    for current_user, allow_admin in [(other, True), (admin, False)]:
        with pytest.raises(HTTPException) as exc:
            check_owner_or_admin("u1", current_user, allow_admin=allow_admin)
        assert exc.value.status_code == 403
