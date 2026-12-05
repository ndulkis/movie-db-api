
import httpx
from app.app import app
from app import rate_limiter

LOGIN = "/api/v1/users/login"

PAYLOAD = {
    "username": "nobody",
    "password": "wrongpass123"
}


async def test_login_rate_limit(async_client, monkeypatch):
    monkeypatch.setattr(rate_limiter, "monotonic", lambda: 100.0)

    for _ in range(5):
        response = await async_client.post(LOGIN, json=PAYLOAD)
        assert response.status_code == 401

    response = await async_client.post(LOGIN, json=PAYLOAD)

    assert response.status_code == 429
    assert response.headers["Retry-After"] == "60"


async def test_different_ip(async_client):

    for _ in range(5):
        await async_client.post(LOGIN, json=PAYLOAD)

    response = await async_client.post(LOGIN, json=PAYLOAD)
    assert response.status_code == 429

    transport = httpx.ASGITransport(
        app=app,
        client=("192.0.2.10", 12345)
    )

    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://test"
    ) as other_client:

        response = await other_client.post(LOGIN, json=PAYLOAD)
        assert response.status_code == 401


async def test_rate_limit_expiration(async_client, monkeypatch):

    current_time = 100.0

    monkeypatch.setattr(
        rate_limiter,
        "monotonic",
        lambda: current_time
    )

    for _ in range(5):
        await async_client.post(LOGIN, json=PAYLOAD)

    response = await async_client.post(LOGIN, json=PAYLOAD)
    assert response.status_code == 429

    current_time += 61

    response = await async_client.post(LOGIN, json=PAYLOAD)
    assert response.status_code == 401

def test_expired_ip_cleanup(monkeypatch):
    current_time = 100.0

    monkeypatch.setattr(
        rate_limiter,
        "monotonic",
        lambda: current_time
    )

    rate_limiter.check_login_rate_limit("192.0.2.1")

    current_time += 30

    rate_limiter.check_login_rate_limit("192.0.2.2")

    current_time += 30

    rate_limiter.check_login_rate_limit("192.0.2.3")

    assert "192.0.2.1" not in rate_limiter.login_attempts
    assert "192.0.2.2" in rate_limiter.login_attempts
    assert "192.0.2.3" in rate_limiter.login_attempts