import json
import requests
from datetime import date
from pathlib import Path
import time

API_URL = "https://www.arbeitnow.com/api/job-board-api"
max_pages = 60
# API dakikada 50 istek sınırı bildiriyor (X-RateLimit-Limit). GitHub runner'ı
# 15. sayfada 429 aldı; IP başkalarıyla paylaşılıyor olabilir. 429 gelince
# bekleyip aynı sayfayı tekrar iste, ancak sınırsız değil.
max_retries = 3


def get_page(page):
    for attempt in range(1, max_retries + 1):
        r = requests.get(API_URL, params={"page": page}, timeout=30)
        if r.status_code != 429:
            r.raise_for_status()
            return r.json()

        try:
            wait = int(r.headers.get("Retry-After", 60))
        except ValueError:
            wait = 60
        print(f"Page {page}: 429 Too Many Requests, waiting {wait} s (attempt {attempt}/{max_retries})")
        time.sleep(wait)

    r = requests.get(API_URL, params={"page": page}, timeout=30)
    r.raise_for_status()
    return r.json()


all_jobs = []
cur_page = 1

while True:
    body = get_page(cur_page)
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
