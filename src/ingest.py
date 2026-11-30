import json
import requests
from datetime import date
from pathlib import Path
import time

max_pages = 60
all_jobs = []
cur_page = 1

while True:
    r = requests.get(
        "https://www.arbeitnow.com/api/job-board-api",
        params = {"page": cur_page},
        timeout = 30
    )
    r.raise_for_status()
    body = r.json()
    all_jobs.extend(body["data"])

    if not body["links"]["next"]:
        break

    if cur_page >= max_pages:
        raise RuntimeError(f"Reached {max_pages} pages and the API still returns a next link. Volume may have grown; raise 'max_pages'.")

    cur_page += 1
    time.sleep(2)

print(f"Pages: {cur_page}")
print(f"Listings: {len(all_jobs)}")

payload = {"data": all_jobs}

stamp = date.today()

raw_dir = Path("data/raw")
raw_dir.mkdir(exist_ok=True, parents=True)
with open(raw_dir / f"arbeitnow_{stamp}.json", "w", encoding="utf-8") as f:
    json.dump(payload, f, ensure_ascii=False, indent=2)
