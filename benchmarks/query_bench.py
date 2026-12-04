# Measures the query costs used in Section 6 of the report.
# Run from the project root: python -m benchmarks.query_bench
# Uses a throwaway database (movie_db_bench) that is dropped at the end.
import os
import random
import re
import time

import bson
from bson import ObjectId
from pymongo import ASCENDING, TEXT, MongoClient

BENCH_DB = "movie_db_bench"
client = MongoClient(os.getenv("MONGO_URI", "mongodb://localhost:27017"))
db = client[BENCH_DB]
random.seed(449)

WORDS = ("the dark night return star space lost city river king queen last first secret "
         "shadow iron storm fire ice blood moon sun ghost dream war love house road edge "
         "silent golden broken hidden wild final empire legend").split()
GENRES = ["Action", "Drama", "Comedy", "Sci-Fi", "Horror", "Romance", "Thriller", "Animation", "Adventure", "Documentary"]


def make_movie():
    return {
        "title": " ".join(random.choice(WORDS).capitalize() for _ in range(random.randint(1, 4))),
        "release_date": f"{random.randint(1950, 2026)}-{random.randint(1, 12):02d}-{random.randint(1, 28):02d}",
        "genres": random.sample(GENRES, random.randint(1, 3)),
        "director": "Director " + str(random.randint(1, 5000)),
        "actors": ["Actor " + str(random.randint(1, 50000)) for _ in range(5)],
        "description": "x" * 300,
        "duration": random.randint(80, 180),
    }


def make_review(movie_id):
    return {"movie_id": movie_id, "user_id": ObjectId(), "rating": random.randint(1, 5), "comment": "x" * 200}


def create_app_indexes():
    # Same indexes as app/database.py, minus (movie_id, _id) so section 3 can show before/after
    db.movies.create_index([("title", TEXT)])
    db.movies.create_index("genres")
    db.movies.create_index("release_date")
    db.reviews.create_index([("movie_id", ASCENDING), ("user_id", ASCENDING)], unique=True)
    db.reviews.create_index("movie_id")


def explain(cursor):
    result = cursor.explain()
    stats = result["executionStats"]
    stages = []
    node = result["queryPlanner"]["winningPlan"]
    node = node.get("queryPlan", node)
    while node:
        label = node["stage"]
        if "keyPattern" in node:
            label += "(" + ", ".join(node["keyPattern"]) + ")"
        stages.append(label)
        node = node.get("inputStage")
    return stats["totalDocsExamined"], stats["totalKeysExamined"], stats["nReturned"], " <- ".join(stages)


def time_ms(make_cursor, runs=20):
    list(make_cursor())
    start = time.perf_counter()
    for _ in range(runs):
        list(make_cursor())
    return (time.perf_counter() - start) / runs * 1000


def document_sizes():
    print("== Document sizes (Section 6.1) ==")
    from pwdlib import PasswordHash
    movie = {"_id": ObjectId(), "title": "Interstellar", "release_date": "2014-11-07",
             "genres": ["Sci-Fi", "Adventure", "Drama"], "director": "Christopher Nolan",
             "actors": ["Matthew McConaughey", "Anne Hathaway", "Jessica Chastain", "Michael Caine", "Casey Affleck"],
             "description": "x" * 300, "duration": 169}
    review = {"_id": ObjectId(), "movie_id": ObjectId(), "user_id": ObjectId(), "rating": 4, "comment": "x" * 200}
    user = {"_id": ObjectId(), "username": "moviefan_2026",
            "password_hash": PasswordHash.recommended().hash("password123"), "role": "user"}
    print(f"movie (300-char description, 5 actors): {len(bson.encode(movie))} bytes")
    print(f"review (200-char comment): {len(bson.encode(review))} bytes")
    print(f"user (argon2 hash): {len(bson.encode(user))} bytes")


def title_search():
    print("\n== Title search vs catalog size (Section 6.2) ==")
    print("app query: case-insensitive $regex, sort _id, limit 20")
    print(f"{'movies':>8} | {'term':<6} | {'docs examined':>13} | {'returned':>8} | {'ms':>6} | plan")
    total = 0
    for target in [10_000, 40_000, 160_000]:
        db.movies.insert_many([make_movie() for _ in range(target - total)])
        total = target
        for term in ["night", "zzzz"]:
            query = {"title": {"$regex": re.escape(term), "$options": "i"}}
            cursor = lambda: db.movies.find(query).sort("_id", 1).limit(20)
            docs, keys, returned, plan = explain(cursor())
            print(f"{total:>8} | {term:<6} | {docs:>13} | {returned:>8} | {time_ms(cursor):>6.1f} | {plan}")


def deep_pagination():
    print("\n== Deep pagination with 160,000 movies (Section 6.2) ==")
    for page in [1, 100, 1000, 5000]:
        cursor = lambda: db.movies.find({}).sort("_id", 1).skip((page - 1) * 20).limit(20)
        docs, keys, returned, plan = explain(cursor())
        print(f"page {page:>5}: index keys examined {keys:>6}, returned {returned}, {time_ms(cursor):.1f} ms")


def reviews_index():
    print("\n== Reviews list before/after the (movie_id, _id) index (Section 6.3.1) ==")
    movie_ids = [m["_id"] for m in db.movies.find({}, {"_id": 1}).limit(2000)]
    popular, typical = movie_ids[0], movie_ids[-1]
    reviews = [make_review(popular) for _ in range(20_000)]
    for movie_id in movie_ids[1:]:
        for _ in range(40):
            reviews.append(make_review(movie_id))
    random.shuffle(reviews)
    db.reviews.insert_many(reviews)
    print(f"{len(reviews)} reviews; popular movie has 20,000, typical movie has 40")

    for label in ["BEFORE", "AFTER"]:
        if label == "AFTER":
            db.reviews.create_index([("movie_id", ASCENDING), ("_id", ASCENDING)])
        for name, movie_id in [("popular", popular), ("typical", typical)]:
            for page in [1, 50]:
                cursor = lambda: db.reviews.find({"movie_id": movie_id}).sort("_id", 1).skip((page - 1) * 20).limit(20)
                docs, keys, returned, plan = explain(cursor())
                print(f"{label:<6} {name:<7} page {page:>2}: docs read {docs:>5}, returned {returned:>2}, "
                      f"{time_ms(cursor):.1f} ms | {plan}")


if __name__ == "__main__":
    client.drop_database(BENCH_DB)
    try:
        create_app_indexes()
        document_sizes()
        title_search()
        deep_pagination()
        reviews_index()
    finally:
        client.drop_database(BENCH_DB)
        print(f"\n{BENCH_DB} dropped")
