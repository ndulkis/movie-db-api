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


class MovieUpdate(BaseModel):

    title: str | None = Field(default=None, min_length=1)
    release_date: date | None = None
    genres: list[str] | None = None
    director: str | None = None
    actors: list[str] | None = None
    description: str | None = None
    duration: int | None = Field(default=None, gt=0)