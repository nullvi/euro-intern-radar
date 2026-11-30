from dotenv import load_dotenv
import psycopg2
import os
import json
from pathlib import Path
from psycopg2.extras import Json, execute_values

load_dotenv()

url = os.getenv("DATABASE_URL")
if not url:
    raise RuntimeError("DATABASE_URL not found, check the .env file. ")

latest = max(Path("data/raw").glob("*.json"), key=lambda p: p.stat().st_mtime)

raw = json.loads(latest.read_text(encoding="utf-8"))

# API şimdilik sözlük dönüyor ama ileride liste dönerse de sorun çıkmasın diye;
jobs = raw["data"] if isinstance(raw, dict) else raw

# Aynı slug birden fazla sayfada görünebiliyor (30 Kasım'da 211 tekrar).
# Tek insert'te aynı anahtar iki kez olursa on conflict hata verir,
# o yüzden slug'a göre tekilleştir (sonraki kopya kalır).
unique_jobs = {job["slug"]: job for job in jobs}
duplicates = len(jobs) - len(unique_jobs)

rows = [("arbeitnow", slug, Json(job)) for slug, job in unique_jobs.items()]

# execute_values satırları tek sorguda gönderiyor; executemany her satır için
# Neon'a ayrı bir istek atıyordu, birkaç bin satırda yavaş.
sql = """
    insert into raw_jobs (source, source_id, payload)
    values %s
    on conflict (source, source_id) do update set last_seen_at = now()
"""

with psycopg2.connect(url) as conn:
    with conn.cursor() as cur:
        cur.execute("select count(*) from raw_jobs")
        before = cur.fetchone()[0]
        execute_values(cur, sql, rows, page_size=1000)

        cur.execute("select count(*) from raw_jobs")
        after = cur.fetchone()[0]
        seen = len(rows)
        inserted = after - before
        updated = seen - inserted

        print(f"Json: {latest.name}")
        print(f"Seen in source: {seen}")
        print(f"Duplicates across pages: {duplicates}")
        print(f"Inserted: {inserted}")
        print(f"Updated: {updated}")
conn.close()