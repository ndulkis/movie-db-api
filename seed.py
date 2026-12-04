# Seed one admin and one regular user (idempotent). Run: python seed.py
# Passwords come from SEED_ADMIN_PASSWORD / SEED_USER_PASSWORD env vars.
import asyncio
import os

from dotenv import load_dotenv

from app.database import users
from app.security import hash_password

load_dotenv()


async def seed():
    for username, role, env_var in [("admin", "admin", "SEED_ADMIN_PASSWORD"), ("user", "user", "SEED_USER_PASSWORD")]:
        password = os.environ[env_var]
        await users.update_one(
            {"username": username},
            {"$setOnInsert": {"username": username, "password_hash": hash_password(password), "role": role}},
            upsert=True,
        )
        print(f"ensured {role}: {username}")


if __name__ == "__main__":
    asyncio.run(seed())
