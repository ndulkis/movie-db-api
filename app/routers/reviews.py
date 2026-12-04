from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query
from pymongo.errors import DuplicateKeyError
from app.database import movies as movies_collection, reviews as reviews_collection
from app.pydantic_schemas.review import ReviewCreate, ReviewUpdate
from app.security import check_owner_or_admin, get_current_user

router = APIRouter(prefix="/api/v1", tags=["Reviews"])


def serialize_review(review: dict) -> dict:
    return {
        "id": str(review["_id"]),
        "movie_id": str(review["movie_id"]),
        "user_id": str(review["user_id"]),
        "rating": review["rating"],
        "comment": review["comment"]
    }


def validate_id(object_id: str, name: str) -> ObjectId:
    if not ObjectId.is_valid(object_id):
        raise HTTPException(
            status_code=400,
            detail=f"Invalid {name} ID"
        )
    return ObjectId(object_id)


async def get_movie_or_404(movie_id: str) -> ObjectId:
    oid = validate_id(movie_id, "movie")
    if await movies_collection.find_one({"_id": oid}, {"_id": 1}) is None:
        raise HTTPException(
            status_code=404,
            detail="Movie not found"
        )
    return oid


async def get_review_or_404(review_id: str) -> dict:
    review = await reviews_collection.find_one({"_id": validate_id(review_id, "review")})
    if review is None:
        raise HTTPException(
            status_code=404,
            detail="Review not found"
        )
    return review


# Get reviews for a movie endpoint

@router.get("/movies/{movie_id}/reviews")
async def get_movie_reviews(
    movie_id: str,
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100)
):

    movie_oid = await get_movie_or_404(movie_id)

    reviews = await reviews_collection.find({"movie_id": movie_oid}).sort("_id", 1).skip((page - 1) * limit).limit(limit).to_list(length=limit)

    return [serialize_review(review) for review in reviews]


# Create a review endpoint

@router.post("/movies/{movie_id}/reviews", status_code=201)
async def create_review(
    movie_id: str,
    review: ReviewCreate,
    current_user: dict = Depends(get_current_user)
):

    review_data = {
        "movie_id": await get_movie_or_404(movie_id),
        "user_id": ObjectId(current_user["id"]),
        **review.model_dump()
    }

    try:
        await reviews_collection.insert_one(review_data)

    except DuplicateKeyError:
        raise HTTPException(
            status_code=409,
            detail="User has already reviewed this movie"
        )

    return serialize_review(review_data)


# Get specific review endpoint

@router.get("/reviews/{review_id}")
async def get_review(review_id: str):
    return serialize_review(await get_review_or_404(review_id))


# Update a review endpoint (owner only)

@router.patch("/reviews/{review_id}")
async def update_review(
    review_id: str,
    review: ReviewUpdate,
    current_user: dict = Depends(get_current_user)
):

    existing = await get_review_or_404(review_id)

    check_owner_or_admin(existing["user_id"], current_user, allow_admin=False)

    review_data = review.model_dump(exclude_unset=True, exclude_none=True)

    if not review_data:
        raise HTTPException(
            status_code=400,
            detail="No fields provided to update"
        )

    await reviews_collection.update_one({"_id": existing["_id"]}, {"$set": review_data})

    return serialize_review(existing | review_data)


# Delete a review endpoint (owner or admin)

@router.delete("/reviews/{review_id}", status_code=204)
async def delete_review(review_id: str, current_user: dict = Depends(get_current_user)):

    existing = await get_review_or_404(review_id)

    check_owner_or_admin(existing["user_id"], current_user, allow_admin=True)

    await reviews_collection.delete_one({"_id": existing["_id"]})
