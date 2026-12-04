from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.database import create_indexes
from app.routers import movies, reviews, users


@asynccontextmanager
async def lifespan(app):
    await create_indexes()
    yield


app = FastAPI(lifespan=lifespan)

# bring in all routes from movies, users, and reviews router files

app.include_router(movies.router)
app.include_router(users.router)
app.include_router(reviews.router)


@app.get("/")
def health_check():
    return {"status": "ok"}
