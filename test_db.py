import os

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

load_dotenv()

url = URL.create(
    "postgresql+psycopg",
    username=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    host=os.getenv("DB_HOST"),
    port=int(os.getenv("DB_PORT", "5432")),
    database=os.getenv("DB_NAME"),
)

engine = create_engine(url)

with engine.connect() as conn:
    row = conn.execute(
        text(
            "SELECT current_database(), current_user, "
            "PostGIS_Version()"
        )
    ).one()

    print("Database:", row[0])
    print("User:", row[1])
    print("PostGIS:", row[2])

print("Python -> PostgreSQL/PostGIS connection OK")
