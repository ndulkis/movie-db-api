import os

from dotenv import load_dotenv

# Must run before importing app: force a separate test database.
load_dotenv()
os.environ["DB_NAME"] = os.getenv("TEST_DB_NAME", "movie_db_test")

# Tests wipe and drop this database, so refuse to run against anything not named *_test
if not os.environ["DB_NAME"].endswith("_test"):
    raise RuntimeError(f"TEST_DB_NAME must end in '_test' (got {os.environ['DB_NAME']!r})")

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-not-for-production")

import httpx  # noqa: E402
import pytest  # noqa: E402

from app.app import app  # noqa: E402
from app.database import client, create_indexes, movies, reviews, settings, users  # noqa: E402
from app.security import hash_password  # noqa: E402
from app.rate_limiter import login_attempts  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
async def test_database():
    await create_indexes()
    yield
    await client.drop_database(settings.db_name)


@pytest.fixture(autouse=True)
async def clean_collections():
    await movies.delete_many({})
    await users.delete_many({})
    await reviews.delete_many({})


@pytest.fixture
async def async_client():
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as ac:
        yield ac


def auth_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


async def login(async_client, username, password) -> str:
    r = await async_client.post("/api/v1/users/login", json={"username": username, "password": password})
    assert r.status_code == 200
    return r.json()["access_token"]


@pytest.fixture
async def admin_token(async_client):
    await users.insert_one({"username": "admin", "password_hash": hash_password("adminpass123"), "role": "admin"})
    return await login(async_client, "admin", "adminpass123")


@pytest.fixture
async def user_token(async_client):
    r = await async_client.post("/api/v1/users/register", json={"username": "regular", "password": "userpass123"})
    assert r.status_code == 201
    return await login(async_client, "regular", "userpass123")

@pytest.fixture(autouse=True)
def reset_rate_limiter():
    login_attempts.clear()
    yield
    login_attempts.clear()