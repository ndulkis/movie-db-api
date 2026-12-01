from pydantic import BaseModel, Field
from datetime import date


class MovieCreate(BaseModel):

    title: str = Field(min_length=1)
    release_date: date
    genres: list[str]
    director: str
    actors: list[str]
    description: str
    duration: int = Field(gt=0)
