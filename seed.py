
import asyncio
import os

from dotenv import load_dotenv

from app.database import client, users, movies, reviews, create_indexes
from app.security import hash_password

load_dotenv()


SAMPLE_MOVIES = [
    {
        "title": "Interstellar",
        "release_date": "2014-11-07",
        "genres": ["Sci-Fi", "Adventure", "Drama"],
        "director": "Christopher Nolan",
        "actors": ["Matthew McConaughey", "Anne Hathaway"],
        "description": "Explorers travel through a wormhole to find a new home for humanity.",
        "duration": 169
    },
    {
        "title": "Inception",
        "release_date": "2010-07-16",
        "genres": ["Sci-Fi", "Action"],
        "director": "Christopher Nolan",
        "actors": ["Leonardo DiCaprio", "Joseph Gordon-Levitt"],
        "description": "A thief enters dreams to manipulate the subconscious.",
        "duration": 148
    },
    {
        "title": "The Dark Knight",
        "release_date": "2008-07-18",
        "genres": ["Action", "Crime", "Drama"],
        "director": "Christopher Nolan",
        "actors": ["Christian Bale", "Heath Ledger"],
        "description": "Batman faces a dangerous criminal known as the Joker.",
        "duration": 152
    },
    {
        "title": "Oppenheimer",
        "release_date": "2023-07-21",
        "genres": ["Drama", "History"],
        "director": "Christopher Nolan",
        "actors": ["Cillian Murphy", "Emily Blunt"],
        "description": "The story of the physicist behind the Manhattan Project.",
        "duration": 180
    },
    {
        "title": "The Matrix",
        "release_date": "1999-03-31",
        "genres": ["Sci-Fi", "Action"],
        "director": "The Wachowskis",
        "actors": ["Keanu Reeves", "Laurence Fishburne"],
        "description": "A programmer discovers that reality is a simulation.",
        "duration": 136
    },
    {
        "title": "The Shawshank Redemption",
        "release_date": "1994-09-23",
        "genres": ["Drama"],
        "director": "Frank Darabont",
        "actors": ["Tim Robbins", "Morgan Freeman"],
        "description": "Two prisoners form a friendship over many years.",
        "duration": 142
    },
    {
        "title": "Pulp Fiction",
        "release_date": "1994-10-14",
        "genres": ["Crime", "Drama"],
        "director": "Quentin Tarantino",
        "actors": ["John Travolta", "Samuel L. Jackson"],
        "description": "Several interconnected stories follow criminals in Los Angeles.",
        "duration": 154
    },
    {
        "title": "Jurassic Park",
        "release_date": "1993-06-11",
        "genres": ["Adventure", "Sci-Fi"],
        "director": "Steven Spielberg",
        "actors": ["Sam Neill", "Laura Dern"],
        "description": "Visitors encounter living dinosaurs at a remote theme park.",
        "duration": 127
    },
    {
        "title": "The Godfather",
        "release_date": "1972-03-24",
        "genres": ["Crime", "Drama"],
        "director": "Francis Ford Coppola",
        "actors": ["Marlon Brando", "Al Pacino"],
        "description": "A powerful crime family faces changes in leadership.",
        "duration": 175
    },
    {
        "title": "Gladiator",
        "release_date": "2000-05-05",
        "genres": ["Action", "Drama", "Adventure"],
        "director": "Ridley Scott",
        "actors": ["Russell Crowe", "Joaquin Phoenix"],
        "description": "A Roman general seeks justice after being betrayed.",
        "duration": 155
    }
]


SAMPLE_REVIEWS = [
    {
        "title": "Interstellar",
        "release_date": "2014-11-07",
        "rating": 5,
        "comment": "Excellent storytelling, visuals, and soundtrack."
    },
    {
        "title": "Inception",
        "release_date": "2010-07-16",
        "rating": 5,
        "comment": "A creative story with impressive action sequences."
    },
    {
        "title": "The Matrix",
        "release_date": "1999-03-31",
        "rating": 4,
        "comment": "An entertaining science fiction movie with a unique concept."
    }
]


async def seed():
    try:
        await create_indexes()

        # Seed administrator and regular user
        for username, role, env_var in [
            ("admin", "admin", "SEED_ADMIN_PASSWORD"),
            ("user", "user", "SEED_USER_PASSWORD")
        ]:
            password = os.environ[env_var]

            await users.update_one(
                {"username": username},
                {
                    "$setOnInsert": {
                        "username": username,
                        "password_hash": hash_password(password),
                        "role": role
                    }
                },
                upsert=True
            )

            print(f"ensured {role}: {username}")

        # Seed sample movies
        for movie in SAMPLE_MOVIES:
            await movies.update_one(
                {
                    "title": movie["title"],
                    "release_date": movie["release_date"]
                },
                {"$setOnInsert": movie},
                upsert=True
            )

            print(f"ensured movie: {movie['title']}")

        # Retrieve the regular user
        user = await users.find_one({"username": "user"})

        # Seed sample reviews
        for review in SAMPLE_REVIEWS:
            movie = await movies.find_one(
                {
                    "title": review["title"],
                    "release_date": review["release_date"]
                }
            )

            review_data = {
                "movie_id": movie["_id"],
                "user_id": user["_id"],
                "rating": review["rating"],
                "comment": review["comment"]
            }

            await reviews.update_one(
                {
                    "movie_id": movie["_id"],
                    "user_id": user["_id"]
                },
                {"$setOnInsert": review_data},
                upsert=True
            )

            print(f"ensured review: {review['title']}")

        print("\nDatabase seeding complete!")

    finally:
        client.close()


if __name__ == "__main__":
    asyncio.run(seed())
