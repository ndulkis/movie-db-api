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
reviews = client[settings.db_name]["reviews"]


async def create_indexes():

    # Movie indexes
    await movies.create_index([("title", "text")])
    await movies.create_index("genres")
    await movies.create_index("release_date")

    # User indexes
    await users.create_index("username", unique=True)

    # Review indexes
    await reviews.create_index([("movie_id", 1), ("user_id", 1)], unique=True)
    await reviews.create_index("movie_id")
    # Lets the reviews list filter by movie and page in _id order straight from the index
    await reviews.create_index([("movie_id", 1), ("_id", 1)])
