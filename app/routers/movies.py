import re
from fastapi import APIRouter, Depends, HTTPException, Query
from bson import ObjectId
from pymongo.errors import OperationFailure
from app.database import client, movies as movies_collection, reviews as reviews_collection
from app.pydantic_schemas.movie import MovieCreate, MovieUpdate
from app.security import require_admin

router = APIRouter(prefix="/api/v1/movies", tags=["Movies"])


# Get movies with filtering and pagination

@router.get("/")
async def get_movies(
    title: str | None = None,
    genre: str | None = None,
    year: int | None = Query(default=None, ge=1, le=9999),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100)
):

    query = {}

    if title:
        query["title"] = {
            "$regex": re.escape(title),
            "$options": "i"
        }

    if genre:
        query["genres"] = genre

    if year is not None:
        query["release_date"] = {
            "$gte": f"{year:04d}-01-01",
            "$lte": f"{year:04d}-12-31"
        }

    skip = (page - 1) * limit

    movies = await movies_collection.find(query).sort("_id", 1).skip(skip).limit(limit).to_list(length=limit)

    for movie in movies:
        movie["id"] = str(movie.pop("_id"))

    return movies


# Get specific movie endpoint

@router.get("/{movie_id}")
async def get_movie(movie_id: str):

    if not ObjectId.is_valid(movie_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid movie ID"
        )

    movie = await movies_collection.find_one(
        {"_id": ObjectId(movie_id)}
    )

    if movie is None:
        raise HTTPException(
            status_code=404,
            detail="Movie not found"
        )

    movie["id"] = str(movie.pop("_id"))

    return movie


# Create a movie endpoint

@router.post("/", status_code=201, dependencies=[Depends(require_admin)])
async def create_movie(movie: MovieCreate):

    movie_data = movie.model_dump(mode="json")

    result = await movies_collection.insert_one(movie_data)

    movie_data.pop("_id")

    return {
        "id": str(result.inserted_id),
        **movie_data
    }


# Update a movie endpoint

@router.patch("/{movie_id}", dependencies=[Depends(require_admin)])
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


# Delete a movie endpoint

@router.delete("/{movie_id}", status_code=204, dependencies=[Depends(require_admin)])
async def delete_movie(movie_id: str):

    if not ObjectId.is_valid(movie_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid movie ID"
        )

    # Delete the movie and its reviews together so no orphaned reviews remain
    async def delete_movie_and_reviews(session=None):
        result = await movies_collection.delete_one({"_id": ObjectId(movie_id)}, session=session)
        if result.deleted_count:
            await reviews_collection.delete_many({"movie_id": ObjectId(movie_id)}, session=session)
        return result.deleted_count

    try:
        async with await client.start_session() as session:
            async with session.start_transaction():
                deleted_count = await delete_movie_and_reviews(session)

    except OperationFailure as e:
        # Code 20 (IllegalOperation): standalone server without transaction support
        if e.code != 20:
            raise
        deleted_count = await delete_movie_and_reviews()

    if deleted_count == 0:
        raise HTTPException(
            status_code=404,
            detail="Movie not found"
        )