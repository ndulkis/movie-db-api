from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.database import create_indexes
from app.routers import movies, users
from app.database import client
from pymongo.errors import PyMongoError


@asynccontextmanager
async def lifespan(app):
    await create_indexes()
    yield


app = FastAPI(lifespan=lifespan)

# bring in all routes from movies and users router files

app.include_router(movies.router)
app.include_router(users.router)


@app.get("/")
def health_check():
    return {"status": "ok"}
