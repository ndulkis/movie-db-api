from motor.motor_asyncio import AsyncIOMotorClient
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    mongo_uri: str
    db_name: str
    jwt_secret_key: str
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60


settings = Settings()
client = AsyncIOMotorClient(settings.mongo_uri)

movies = client[settings.db_name]["movies"]
users = client[settings.db_name]["users"]


async def create_indexes():

    # Movie indexes
    await movies.create_index([("title", "text")])
    await movies.create_index("genres")
    await movies.create_index("release_date")

    # User indexes
    await users.create_index("username", unique=True)