import pytest

from tests.conftest import auth_headers, login
from tests.test_movies import MISSING_ID, create as create_movie

REVIEW = {"rating": 4, "comment": "Great movie."}


def movie_reviews_url(movie_id):
    return f"/api/v1/movies/{movie_id}/reviews"


def review_url(review_id):
    return f"/api/v1/reviews/{review_id}"


@pytest.fixture
async def movie_id(async_client, admin_token):
    return (await create_movie(async_client, admin_token))["id"]


@pytest.fixture
async def other_user_token(async_client):
    r = await async_client.post("/api/v1/users/register", json={"username": "other", "password": "otherpass123"})
    assert r.status_code == 201
    return await login(async_client, "other", "otherpass123")


@pytest.fixture
async def review(async_client, movie_id, user_token):
    r = await async_client.post(movie_reviews_url(movie_id), json=REVIEW, headers=auth_headers(user_token))
    assert r.status_code == 201
    return r.json()


# Success paths

async def test_create_review(async_client, movie_id, user_token, review):
    me = (await async_client.get("/api/v1/users/me", headers=auth_headers(user_token))).json()
    assert review["id"]
    assert review | {"id": None} == {"id": None, "movie_id": movie_id, "user_id": me["id"], **REVIEW}


async def test_get_review(async_client, review):
    r = await async_client.get(review_url(review["id"]))
    assert r.status_code == 200
    assert r.json() == review


async def test_list_movie_reviews_paginated(async_client, movie_id, review, other_user_token, admin_token):
    for token in [other_user_token, admin_token]:
        r = await async_client.post(movie_reviews_url(movie_id), json=REVIEW, headers=auth_headers(token))
        assert r.status_code == 201

    r = await async_client.get(movie_reviews_url(movie_id))
    assert r.status_code == 200
    assert len(r.json()) == 3 and r.json()[0] == review

    page1 = (await async_client.get(movie_reviews_url(movie_id), params={"page": 1, "limit": 2})).json()
    page2 = (await async_client.get(movie_reviews_url(movie_id), params={"page": 2, "limit": 2})).json()
    assert len(page1) == 2 and len(page2) == 1
    assert not {x["id"] for x in page1} & {x["id"] for x in page2}


async def test_owner_patch_preserves_fields(async_client, review, user_token):
    r = await async_client.patch(review_url(review["id"]), json={"rating": 2}, headers=auth_headers(user_token))
    assert r.status_code == 200
    assert r.json() == review | {"rating": 2}
    assert (await async_client.get(review_url(review["id"]))).json() == review | {"rating": 2}


@pytest.mark.parametrize("deleter", ["user_token", "admin_token"])
async def test_owner_or_admin_delete(async_client, review, deleter, request):
    token = request.getfixturevalue(deleter)
    r = await async_client.delete(review_url(review["id"]), headers=auth_headers(token))
    assert r.status_code == 204
    assert (await async_client.get(review_url(review["id"]))).status_code == 404


# Consistency & conflicts

async def test_duplicate_review(async_client, movie_id, review, user_token):
    r = await async_client.post(movie_reviews_url(movie_id), json=REVIEW, headers=auth_headers(user_token))
    assert r.status_code == 409
    assert r.json() == {"detail": "User has already reviewed this movie"}


async def test_delete_movie_deletes_reviews(async_client, movie_id, review, admin_token):
    r = await async_client.delete(f"/api/v1/movies/{movie_id}", headers=auth_headers(admin_token))
    assert r.status_code == 204
    assert (await async_client.get(review_url(review["id"]))).status_code == 404


# Validation & errors

async def test_invalid_object_ids(async_client, user_token):
    h = auth_headers(user_token)
    assert (await async_client.get(movie_reviews_url("bad-id"))).status_code == 400
    assert (await async_client.post(movie_reviews_url("bad-id"), json=REVIEW, headers=h)).status_code == 400
    assert (await async_client.get(review_url("bad-id"))).status_code == 400
    assert (await async_client.patch(review_url("bad-id"), json={"rating": 1}, headers=h)).status_code == 400
    assert (await async_client.delete(review_url("bad-id"), headers=h)).status_code == 400


async def test_missing_movie_or_review(async_client, user_token):
    h = auth_headers(user_token)
    assert (await async_client.get(movie_reviews_url(MISSING_ID))).status_code == 404
    assert (await async_client.post(movie_reviews_url(MISSING_ID), json=REVIEW, headers=h)).status_code == 404
    assert (await async_client.get(review_url(MISSING_ID))).status_code == 404
    assert (await async_client.patch(review_url(MISSING_ID), json={"rating": 1}, headers=h)).status_code == 404
    assert (await async_client.delete(review_url(MISSING_ID), headers=h)).status_code == 404


async def test_empty_patch(async_client, review, user_token):
    r = await async_client.patch(review_url(review["id"]), json={}, headers=auth_headers(user_token))
    assert r.status_code == 400


@pytest.mark.parametrize("payload", [
    {"rating": 0, "comment": "ok"},
    {"rating": 6, "comment": "ok"},
    {"rating": 3, "comment": ""},
])
async def test_invalid_review_payload(async_client, movie_id, user_token, payload):
    r = await async_client.post(movie_reviews_url(movie_id), json=payload, headers=auth_headers(user_token))
    assert r.status_code == 422


# Auth & RBAC

async def test_unauthenticated_writes(async_client, movie_id, review):
    assert (await async_client.post(movie_reviews_url(movie_id), json=REVIEW)).status_code == 401
    assert (await async_client.patch(review_url(review["id"]), json={"rating": 1})).status_code == 401
    assert (await async_client.delete(review_url(review["id"]))).status_code == 401


async def test_other_user_forbidden(async_client, review, other_user_token):
    h = auth_headers(other_user_token)
    assert (await async_client.patch(review_url(review["id"]), json={"rating": 1}, headers=h)).status_code == 403
    assert (await async_client.delete(review_url(review["id"]), headers=h)).status_code == 403


async def test_admin_cannot_patch_others_review(async_client, review, admin_token):
    r = await async_client.patch(review_url(review["id"]), json={"rating": 1}, headers=auth_headers(admin_token))
    assert r.status_code == 403
