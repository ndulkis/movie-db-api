# movie-db-api
Our Movie Database API lets users browse, search, and manage movies. Each movie stores title, release date, genres, director, actors, description, and duration. Registered users can post one review (rating 1–5 plus a comment) per movie. REST endpoints list, search by title/genre/year, view, add, update, and delete movies, and manage reviews. MongoDB stores the data. 

The API also implements IP-based login rate limiting
using a sliding window algorithm to mitigate brute-force
attacks and reduce authentication abuse.

Built with FastAPI, Motor (async MongoDB driver), Pydantic, Argon2 password hashing (pwdlib), and JWT auth (PyJWT).

## Requirements
- Python 3.12 or newer
- A running MongoDB server (local install or Atlas)

## Setup
```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # then fill in the values
```

`.env` settings:

| Variable | Purpose |
|---|---|
| `MONGO_URI` | MongoDB connection string |
| `DB_NAME` | Database used by the app |
| `JWT_SECRET_KEY` | Secret used to sign tokens (use a long random string) |
| `JWT_ALGORITHM` | Signing algorithm, default `HS256` |
| `JWT_EXPIRE_MINUTES` | Token lifetime, default 60 |
| `SEED_ADMIN_PASSWORD` / `SEED_USER_PASSWORD` | Passwords for the accounts `seed.py` creates |
| `TEST_DB_NAME` | Database the tests use; must end in `_test` |

## Run
```bash
python seed.py                     # creates the "admin" and "user" accounts (safe to rerun)
uvicorn app.app:app --reload
```
Interactive docs: http://127.0.0.1:8000/docs

Admin accounts can only be created by `seed.py`; registering through the API always creates a regular user.


## Rate Limiting
The login endpoint (`POST /api/v1/users/login`) uses
an IP-based sliding window rate limiter.

- Maximum: 5 login requests per IP address.
- Time window: 60 seconds.
- Both successful and unsuccessful login attempts with valid request bodies count.
- Excess requests return HTTP 429 Too Many Requests.
- The Retry-After header indicates how many seconds to wait.
- Expired IP records are automatically removed when new
  login requests arrive.

### Example Response
HTTP 429 Too Many Requests

Response header:

    Retry-After: 56

Response body:

    {
        "detail": "Too many login attempts. Try again later."
    }

### Security Benefits
- Mitigates brute-force login attacks.
- Reduces authentication endpoint abuse.
- Limits unnecessary password verification workload.

### Limitations
Rate limiting state is stored in memory within a single
server process and is reset when the application restarts.
Shared IP addresses are subject to the same request limit.
The number of active IP records has no fixed upper bound.

For distributed deployment, Redis could provide shared
rate limiting state across multiple API instances.

## Tests
```bash
pytest -v
```
Tests run against `TEST_DB_NAME` (default `movie_db_test`), which is emptied between tests and dropped at the end. They refuse to start if the name doesn't end in `_test`.

### Rate Limiting Tests

Run the rate limiting tests independently:

    python -m pytest tests/test_rate_limiting.py -v

The four automated tests verify:

- Login request limit and Retry-After header.
- Independent rate limits for different IP addresses.
- Sliding window expiration.
- Automatic cleanup of expired IP records.

### Test Results

- Original project tests: 53 passed.
- New rate limiting tests: 4 passed.
- Full regression suite: 57 passed.
- Failed tests: 0.

Tested with Python 3.12.10 and MongoDB 9.0.8.


## Benchmarks
The scaling numbers in our report come from two scripts. Both use a throwaway `movie_db_bench` database that is dropped when they finish, and both need MongoDB running.
```bash
python -m benchmarks.query_bench   # document sizes, title search vs catalog size, deep pages, reviews index before/after
python -m benchmarks.login_bench   # Argon2 timing and how a burst of 20 logins affects a movie search
```
`query_bench` uses a fixed random seed, so its document counts repeat exactly; timings vary by machine. To see `login_bench` before the Argon2 thread fix, run it on commit `cffa6a3`.

The login benchmark temporarily mocks the rate limiter
to isolate Argon2 authentication performance.
Normal API requests remain rate limited.

## Endpoints
| Method | Path | Auth |
|---|---|---|
| GET | `/` | Public (health check) |
| GET | `/api/v1/movies/?title=&genre=&year=&page=&limit=` | Public |
| GET | `/api/v1/movies/{movie_id}` | Public |
| POST | `/api/v1/movies/` | Admin |
| PATCH | `/api/v1/movies/{movie_id}` | Admin |
| DELETE | `/api/v1/movies/{movie_id}` (also deletes its reviews) | Admin |
| POST | `/api/v1/users/register` | Public |
| POST | `/api/v1/users/login` | Public (returns a Bearer token; rate limited to 5 requests per IP per minute) |
| GET | `/api/v1/users/me` | Logged in |
| GET | `/api/v1/movies/{movie_id}/reviews?page=&limit=` | Public |
| POST | `/api/v1/movies/{movie_id}/reviews` | Logged in (one review per movie) |
| GET | `/api/v1/reviews/{review_id}` | Public |
| PATCH | `/api/v1/reviews/{review_id}` | Review owner only |
| DELETE | `/api/v1/reviews/{review_id}` | Review owner or admin |

Send the token as `Authorization: Bearer <token>`.

## Indexes
Created on startup in `app/database.py`:
- `movies`: text index on `title`, plus indexes on `genres` and `release_date`
- `users`: unique index on `username`
- `reviews`: unique index on `(movie_id, user_id)`, an index on `movie_id`, and an index on `(movie_id, _id)` for paging through a movie's reviews
