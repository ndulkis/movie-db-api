# Measures how a burst of logins affects other requests (Section 6.3.3 of the report).
# Run from the project root: python -m benchmarks.login_bench
# Uses a throwaway database (movie_db_bench) that is dropped at the end.
import asyncio
import os
import statistics
import time
from unittest.mock import patch

os.environ["DB_NAME"] = "movie_db_bench"
os.environ.setdefault("MONGO_URI", "mongodb://localhost:27017")
os.environ.setdefault("JWT_SECRET_KEY", "bench-secret-key-that-is-long-enough-32b")

import httpx  # noqa: E402

from app.app import app  # noqa: E402
from app.database import client, settings, users  # noqa: E402
from app.security import hash_password, verify_password  # noqa: E402

LOGINS = 20
RUNS = 5


async def main():
    await client.drop_database(settings.db_name)
    try:
        stored_hash = hash_password("benchpass123")
        start = time.perf_counter()
        for _ in range(20):
            verify_password("benchpass123", stored_hash)
        print(f"one Argon2 verify: {(time.perf_counter() - start) / 20 * 1000:.1f} ms")

        await users.insert_one({"username": "bench", "password_hash": stored_hash, "role": "user"})
        login_body = {"username": "bench", "password": "benchpass123"}

        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://bench") as ac:
            await ac.get("/api/v1/movies/")

            waits = []
            for _ in range(RUNS):
                logins = [asyncio.create_task(ac.post("/api/v1/users/login", json=login_body)) for _ in range(LOGINS)]
                await asyncio.sleep(0)
                start = time.perf_counter()
                search = await ac.get("/api/v1/movies/")
                waits.append((time.perf_counter() - start) * 1000)
                results = await asyncio.gather(*logins)
                assert search.status_code == 200
                assert all(r.status_code == 200 for r in results)
            runs = ", ".join(f"{w:.0f}" for w in waits)
            print(f"movie search during {LOGINS} concurrent logins: median {statistics.median(waits):.0f} ms (runs: {runs})")

            start = time.perf_counter()
            await asyncio.gather(*[ac.post("/api/v1/users/login", json=login_body) for _ in range(LOGINS)])
            print(f"{LOGINS} concurrent logins finished in {(time.perf_counter() - start) * 1000:.0f} ms")
    finally:
        await client.drop_database(settings.db_name)
        print(f"{settings.db_name} dropped")


if __name__ == "__main__":
    # Isolate Argon2 performance from login rate limiting.
    with patch("app.routers.users.check_login_rate_limit",
               return_value=None):
        asyncio.run(main())