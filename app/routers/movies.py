from fastapi import APIRouter
from app.database import movies as movies_collection
from app.pydantic_schemas.movie import MovieCreate

router = APIRouter(prefix="/movies", tags=["Movies"])


@router.get("/")
def movie_health_check():
    return {"status": "ok"}


@router.post("/", status_code=201)
async def create_movie(movie: MovieCreate):

    movie_data = movie.model_dump(mode="json")

    result = await movies_collection.insert_one(movie_data)

    movie_data.pop("_id")

    return {
        "id": str(result.inserted_id),
        **movie_data
    }