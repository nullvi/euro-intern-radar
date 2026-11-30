# Euro Intern Radar

A data pipeline that collects job listings from the Arbeitnow API and keeps only internships, working-student (Werkstudent) and junior roles. It runs on its own every six hours and publishes the result to a public dashboard.

I built it for my own internship search. The same listing is often reposted under a new link, and closed listings stay visible for weeks. This pipeline keeps every raw record, merges reposts into one listing and tracks which listings are still online.

Since 30 August 2026 it has collected 30,536 raw records and 2,468 unique junior listings (as of 30 November 2026).

**Live dashboard:** https://euro-intern-radar.streamlit.app/

![Dashboard showing the active junior listings from the latest fetch](docs/images/dashboard.png)

*The dashboard on 23 November 2026.*

## Architecture

```
Arbeitnow API  →  data/raw/*.json  →  Neon Postgres (raw_jobs)
                                          ↓
                                    staged_jobs (view)
                                          ↓
                                    jobs (filtered + deduplicated)
                                          ↓
                              Streamlit Cloud  ←  GitHub Actions cron
```

- **Ingest** (`src/ingest.py`) fetches every page the API serves and saves them to one JSON file before anything touches the database, so a failed load can be retried from the file without calling the API again.
- **`raw_jobs`** stores each listing exactly as the API returned it, as `jsonb`, so a bug in a later step can be fixed by rewriting SQL instead of re-fetching data the API no longer serves.
- **`staged_jobs`** is a view that turns the `jsonb` into flat columns. It copies nothing, so `raw_jobs` stays the single source of truth.
- **`jobs`** keeps junior roles only, merges reposts into one row and records when each listing was first and last seen. Reposts are matched on content (title + company + location), not on the link, because the source republishes the same listing under a new URL.
- **Streamlit** shows only listings that appeared in the latest fetch.
- **GitHub Actions** runs the three steps in order every six hours.
- **Keep-alive** (`src/keepalive.py`) is a separate workflow that opens the dashboard in a headless browser every two hours, so Streamlit does not put it to sleep. It has no access to the database secret.

## Design decisions

- **No Airflow, no dbt.** The pipeline is three steps and two SQL models; at this size the setup cost is bigger than the problem they solve. The cost: no lineage graph, no automatic retries, no test framework. They are the first tools I would add with a second data source.
- **Neon instead of a local Postgres in Docker.** A managed database is reachable from both my laptop and GitHub Actions, so CI needs no database service. The cost: an external dependency and the limits of a free tier.
- **Nothing is deleted.** A listing that disappears from the source is marked inactive, not removed. The API has no history, so deleted data could never come back, and keeping it shows how long a listing stayed online. The cost: every query for current listings has to filter on `is_active`.
- **Inactive does not mean closed.** `is_active = false` only means "not in the latest fetch". Whether the position was filled is unknown.
- **Seniority is filtered in the pipeline; field and country are not.** A filter applied at write time cannot be undone without reloading, while field and country are user preferences, so they belong in the dashboard. The cost: `jobs` also contains non-tech roles and roles outside Europe.

Full decision log with context and trade-offs: [docs/decisions.md](docs/decisions.md)

## Schedule

The pipeline runs at 00:23, 06:23, 12:23 and 18:23 UTC and can also be started by hand. Each run follows the API's `next` links until the last page: about 28 pages, 5,500 listings and roughly the last seven days. A late or skipped run therefore loses nothing, and the schedule only decides how fresh the dashboard is.

This was not always the case. Until 30 November 2026 the pipeline fetched only the first page, about 300 listings, and depended on GitHub starting runs on time. GitHub often starts scheduled runs hours late or skips them: in late November it ran about two of the four daily runs, with gaps of up to 15 hours. A check against the API found 1,671 older listings that the pipeline had never seen. Details: decisions 017 and 021 in [docs/decisions.md](docs/decisions.md).

## Known limitations

- **About seven days of history in the source.** The API serves roughly the last week. A listing that is posted and removed within the gap between two runs is never seen. With runs every six hours this is rare, but it is not impossible.
- **No monitoring.** HTTP errors and the 60-page cap fail the run, but a quieter change in the API, such as serving fewer pages, still shows green. Run statistics are printed to the log, and nothing checks them automatically.
- **Shallow duplicate detection.** Only differences in letter case and spacing are caught. "United Media" and "Unitedmedia" count as two listings.
- **Slow first load.** Streamlit Community Cloud puts the app to sleep after 12 hours without visitors. The keep-alive workflow prevents this, but GitHub can delay or skip scheduled runs, so the app may still occasionally open on a wake-up screen. Neon suspends the database after 5 minutes idle, so the first query takes a few seconds.
- **One source.** Only Arbeitnow for now, so there is no cross-source duplicate detection yet.

## Running locally

Requires Python 3.12 and a Postgres database (the Neon free tier is enough). Run every command from the repository root.

1. Clone the repository and install the dependencies:
   ```
   git clone https://github.com/nullvi/euro-intern-radar.git
   cd euro-intern-radar
   pip install -r requirements.txt
   ```
2. Copy `.env.example` to `.env` and set `DATABASE_URL` to your connection string.
3. Create the tables. The order matters: the view in `002` uses a column that `004` adds.
   ```
   python src/run_sql.py sql/001_raw_jobs.sql
   python src/run_sql.py sql/003_jobs.sql
   python src/run_sql.py sql/004_lifecycle.sql
   python src/run_sql.py sql/002_staged_jobs.sql
   ```
4. Run the pipeline (the same three steps GitHub Actions runs):
   ```
   python src/ingest.py
   python src/load_raw.py
   python src/run_sql.py sql/refresh_jobs.sql
   ```
5. Start the dashboard:
   ```
   streamlit run app/streamlit_app.py
   ```
