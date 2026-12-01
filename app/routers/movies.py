from fastapi import APIRouter, HTTPException
from bson import ObjectId
from app.database import movies as movies_collection
from app.pydantic_schemas.movie import MovieCreate, MovieUpdate
import re

router = APIRouter(prefix="/api/v1/movies", tags=[  "Movies"])


@router.get("/")
async def get_movies(title: str | None = None):

    query = {}

    if title:
        query["title"] = {
            "$regex": re.escape(title),
            "$options": "i"
        }

    movies = await movies_collection.find(query).to_list(length=100)

    for movie in movies:
        movie["id"] = str(movie.pop("_id"))

    return movies


# Get specific movie endpt

@router.get("/")
async def get_movies(title: str | None = None, genre: str | None = None):

    query = {}

    if title:
        query["title"] = {
            "$regex": re.escape(title),
            "$options": "i"
        }

    if genre:
        query["genres"] = genre

    movies = await movies_collection.find(query).to_list(length=100)

    for movie in movies:
        movie["id"] = str(movie.pop("_id"))

    return movies



#Create a movie endpt
@router.post("/", status_code=201)
async def create_movie(movie: MovieCreate):

    movie_data = movie.model_dump(mode="json")

    result = await movies_collection.insert_one(movie_data)

    movie_data.pop("_id")

    return {
        "id": str(result.inserted_id),
        **movie_data
    }


#update 1 movie endpt
@router.patch("/{movie_id}")
async def update_movie(movie_id: str, movie: MovieUpdate):

    if not ObjectId.is_valid(movie_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid movie ID"
        )

    movie_data = movie.model_dump(
        mode="json",
        exclude_unset=True,
        exclude_none=True
    )

    if not movie_data:
        raise HTTPException(
            status_code=400,
            detail="No fields provided to update"
        )

    result = await movies_collection.update_one(
        {"_id": ObjectId(movie_id)},
        {"$set": movie_data}
    )

    if result.matched_count == 0:
        raise HTTPException(
            status_code=404,
            detail="Movie not found"
        )

    updated_movie = await movies_collection.find_one(
        {"_id": ObjectId(movie_id)}
    )

    updated_movie["id"] = str(updated_movie.pop("_id"))

    return updated_movie


# Delete Endpt

@router.delete("/{movie_id}", status_code=204)
async def delete_movie(movie_id: str):

    if not ObjectId.is_valid(movie_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid movie ID"
        )

    result = await movies_collection.delete_one(
        {"_id": ObjectId(movie_id)}
    )

    if result.deleted_count == 0:
        raise HTTPException(
            status_code=404,
            detail="Movie not found"
        )