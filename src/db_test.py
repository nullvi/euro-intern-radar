from dotenv import load_dotenv
import psycopg2
import os

load_dotenv()

url = os.getenv("DATABASE_URL")

if not url:
    raise RuntimeError("DATABASE_URL not found, check the .env file. ")

with psycopg2.connect(url) as conn:
    with conn.cursor() as cur:
        cur.execute("SELECT version()")
        output = cur.fetchone()[0]
        print(output)
conn.close()