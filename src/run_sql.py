from dotenv import load_dotenv
import psycopg2
import os
import sys
from pathlib import Path

load_dotenv()

url = os.getenv("DATABASE_URL")

if not url:
    raise RuntimeError("DATABASE_URL not found, check the .env file. ")

path = sys.argv[1]
degisken = Path(path).read_text(encoding = "utf-8")

with psycopg2.connect(url) as conn:
    with conn.cursor() as cur:
        cur.execute(degisken)

conn.close()
print(f"executed: {path}")
