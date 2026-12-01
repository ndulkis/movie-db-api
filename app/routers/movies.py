from fastapi import APIRouter, HTTPException
from bson import ObjectId
from app.database import movies as movies_collection
from app.pydantic_schemas.movie import MovieCreate

router = APIRouter(prefix="/api/v1/movies", tags=[  "Movies"])


@router.get("/")
async def get_movies():

    movies = await movies_collection.find().to_list(length=100)

    for movie in movies:
        movie["id"] = str(movie.pop("_id"))

    return movies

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

@router.post("/", status_code=201)
async def create_movie(movie: MovieCreate):

    movie_data = movie.model_dump(mode="json")

    result = await movies_collection.insert_one(movie_data)

    movie_data.pop("_id")

    return {
        "id": str(result.inserted_id),
        **movie_data
    }