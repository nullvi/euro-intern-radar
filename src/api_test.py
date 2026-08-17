import json
import requests
from datetime import date


r = requests.get(
    "https://www.arbeitnow.com/api/job-board-api",
    params = {"page": 1},
    timeout = 30
)
r.raise_for_status()

payload = r.json()

stamp = date.today()
with open(f"data/raw/arbeitnow_{stamp}.json", "w", encoding="utf-8") as f:
    json.dump(payload, f, ensure_ascii=False, indent=2)
