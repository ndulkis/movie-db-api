from pydantic import BaseModel, Field


class ReviewCreate(BaseModel):

    rating: int = Field(ge=1, le=5)
    comment: str = Field(min_length=1, max_length=1000)


class ReviewUpdate(BaseModel):

    rating: int | None = Field(default=None, ge=1, le=5)
    comment: str | None = Field(default=None, min_length=1, max_length=1000)
