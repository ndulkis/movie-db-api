import pytest

from app.database import users
from tests.conftest import auth_headers
from tests.test_users_auth import expired_token

MOVIES = "/api/v1/movies/"
MISSING_ID = "507f1f77bcf86cd799439011"


def movie(**overrides):
    data = {
        "title": "The Matrix",
        "release_date": "1999-03-31",
        "genres": ["Action", "Sci-Fi"],
        "director": "Wachowskis",
        "actors": ["Keanu Reeves"],
        "description": "A hacker learns the truth.",
        "duration": 136,
    }
    return data | overrides


async def create(async_client, admin_token, **overrides):
    r = await async_client.post(MOVIES, json=movie(**overrides), headers=auth_headers(admin_token))
    assert r.status_code == 201
    return r.json()


# Success paths

async def test_create_and_get_movie(async_client, admin_token):
    created = await create(async_client, admin_token)
    assert created["id"] and created["title"] == "The Matrix"

    r = await async_client.get(f"{MOVIES}{created['id']}")
    assert r.status_code == 200
    assert r.json() == created

    r = await async_client.get(MOVIES)
    assert r.status_code == 200
    assert [m["id"] for m in r.json()] == [created["id"]]


async def test_patch_movie_preserves_fields(async_client, admin_token):
    created = await create(async_client, admin_token)
    r = await async_client.patch(f"{MOVIES}{created['id']}", json={"duration": 150}, headers=auth_headers(admin_token))
    assert r.status_code == 200
    assert r.json() == created | {"duration": 150}


async def test_delete_movie(async_client, admin_token):
    created = await create(async_client, admin_token)
    r = await async_client.delete(f"{MOVIES}{created['id']}", headers=auth_headers(admin_token))
    assert r.status_code == 204
    assert (await async_client.get(f"{MOVIES}{created['id']}")).status_code == 404


# Search, filtering & pagination

@pytest.fixture
async def catalog(async_client, admin_token):
    await create(async_client, admin_token)
    await create(async_client, admin_token, title="Matrix Reloaded", release_date="2003-05-15", genres=["Action"])
    await create(async_client, admin_token, title="Toy Story", release_date="1995-11-22", genres=["Animation"])
    await create(async_client, admin_token, title="What? (1.0)", release_date="1999-01-01", genres=["Comedy"])


async def titles(async_client, **params):
    r = await async_client.get(MOVIES, params=params)
    assert r.status_code == 200
    return sorted(m["title"] for m in r.json())


@pytest.mark.parametrize("params, expected", [
    ({"title": "mAtRiX"}, ["Matrix Reloaded", "The Matrix"]),
    ({"title": "(1.0)"}, ["What? (1.0)"]),
    ({"title": ".*"}, []),
    ({"genre": "Action"}, ["Matrix Reloaded", "The Matrix"]),
    ({"year": 1999}, ["The Matrix", "What? (1.0)"]),
    ({"title": "matrix", "genre": "Action", "year": 2003}, ["Matrix Reloaded"]),
])
async def test_filters(async_client, catalog, params, expected):
    assert await titles(async_client, **params) == expected


async def test_pagination(async_client, catalog):
    page1 = (await async_client.get(MOVIES, params={"page": 1, "limit": 3})).json()
    page2 = (await async_client.get(MOVIES, params={"page": 2, "limit": 3})).json()
    assert len(page1) == 3 and len(page2) == 1
    assert not {m["id"] for m in page1} & {m["id"] for m in page2}


# Validation & error paths

async def test_invalid_object_id(async_client, admin_token):
    h = auth_headers(admin_token)
    assert (await async_client.get(f"{MOVIES}bad-id")).status_code == 400
    assert (await async_client.patch(f"{MOVIES}bad-id", json={"duration": 1}, headers=h)).status_code == 400
    assert (await async_client.delete(f"{MOVIES}bad-id", headers=h)).status_code == 400


async def test_nonexistent_movie(async_client, admin_token):
    h = auth_headers(admin_token)
    assert (await async_client.get(f"{MOVIES}{MISSING_ID}")).status_code == 404
    assert (await async_client.patch(f"{MOVIES}{MISSING_ID}", json={"duration": 1}, headers=h)).status_code == 404
    assert (await async_client.delete(f"{MOVIES}{MISSING_ID}", headers=h)).status_code == 404


async def test_empty_patch(async_client, admin_token):
    created = await create(async_client, admin_token)
    r = await async_client.patch(f"{MOVIES}{created['id']}", json={}, headers=auth_headers(admin_token))
    assert r.status_code == 400


@pytest.mark.parametrize("overrides", [{"title": ""}, {"duration": 0}, {"release_date": "not-a-date"}])
async def test_invalid_movie_create(async_client, admin_token, overrides):
    r = await async_client.post(MOVIES, json=movie(**overrides), headers=auth_headers(admin_token))
    assert r.status_code == 422


@pytest.mark.parametrize("params", [{"year": 0}, {"page": 0}, {"limit": 101}])
async def test_invalid_query_params(async_client, params):
    assert (await async_client.get(MOVIES, params=params)).status_code == 422


# Auth & RBAC

def write_requests():
    return [
        ("POST", MOVIES, movie()),
        ("PATCH", f"{MOVIES}{MISSING_ID}", {"duration": 1}),
        ("DELETE", f"{MOVIES}{MISSING_ID}", None),
    ]


@pytest.mark.parametrize("method, url, body", write_requests())
async def test_writes_unauthenticated(async_client, user_token, method, url, body):
    sub = str((await users.find_one({"username": "regular"}))["_id"])
    for headers in [{}, auth_headers("not.a.jwt"), auth_headers(expired_token(sub))]:
        r = await async_client.request(method, url, json=body, headers=headers)
        assert r.status_code == 401, headers


@pytest.mark.parametrize("method, url, body", write_requests())
async def test_writes_forbidden_for_user(async_client, user_token, method, url, body):
    r = await async_client.request(method, url, json=body, headers=auth_headers(user_token))
    assert r.status_code == 403
