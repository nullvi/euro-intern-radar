# Design decisions

Why the pipeline looks the way it does. Newest entries at the bottom.

## 001 - No Airflow, no dbt in v1

*2026-08-27*

**Context:** The pipeline has two transformation steps and runs once a day.

**Decision:** Plain SQL files applied by a small Python runner, scheduled with a GitHub Actions cron.

**Trade-off:** No lineage graph, no automatic retries, no test framework. At two models the setup cost of dbt and Airflow is larger than the problem they solve. Both are in the v2 backlog and would be the first things added if a second source appeared.

## 002 - source_id is the slug, not the URL

*2026-08-27*

**Context:** Arbeitnow records carry no numeric id. Only `slug` and `url` are unique across all 175 records.

**Decision:** Use `slug` as the natural key.

**Trade-off:** The slug is vendor-controlled and could change format. It is still the safer choice: the same API response served two different domains, `arbeitnow.com` and `arbeitnow.co.uk`, so a URL-keyed table would have stored the same job twice.

## 003 - Neon instead of a local or containerised Postgres

*2026-08-29*

**Context:** The pipeline needs a Postgres instance that both a laptop and a GitHub Actions runner can reach.

**Decision:** Neon, a managed serverless Postgres, connection string kept in `.env`.

**Trade-off:** A hosted dependency and a free-tier ceiling. In exchange, CI needs no database service and there is no Docker setup to learn before the actual data work starts.

## 004 - The raw layer stores the payload untouched

*2026-08-29*

**Context:** The API response is a dict with `data`, `links` and `meta`, and one field turned out to have an inconsistent type.

**Decision:** `raw_jobs` keeps the whole record as `jsonb`, with only `source`, `source_id` and `fetched_at` lifted out. No parsing, no cleaning, no filtering on the way in.

**Trade-off:** Storage is larger and raw rows are not directly queryable. But a schema mistake downstream is repairable by rewriting a view instead of re-fetching data that the API no longer serves. One call only returns an 18-hour window, so lost history cannot be recovered.

## 005 - Idempotency lives in a database constraint

*2026-08-30*

**Context:** The loader will run daily on overlapping data and must not create duplicates.

**Decision:** A `unique (source, source_id)` constraint plus `on conflict (source, source_id) do nothing` on insert.

**Trade-off:** Rejected rows are silently dropped rather than reported. The alternative, checking for existence before inserting, breaks under concurrent runs and costs a round trip per row. Verified by loading the same file twice: the row count stayed at 175.

## 006 - staged_jobs is a view, not a table

*2026-08-31*

**Context:** Downstream code needs flat columns, but `raw_jobs` has to remain the single source of truth.

**Decision:** A view over `raw_jobs` that extracts the fields from the payload. `create or replace` so the migration can be re-run.

**Trade-off:** Recomputed on every query, and `create or replace` refuses column changes without a drop. Acceptable at this row count. If it grows, the same SQL becomes a materialized view.

## 007 - Type checking is narrow and deliberate

*2026-08-31*

**Context:** One record out of 175 returns `job_types` as an object, `{"1": "entry"}`, instead of an array. Unguarded, it fails the whole view with `cannot extract elements from an object`, not just that row.

**Decision:** Guard `tags` and `job_types` with `jsonb_typeof(...) = 'array'` and fall back to null.

**Trade-off:** The casts on `remote` and `created_at` are left unguarded, so a type change there would still break the view. Guarding fields where no anomaly has been observed adds noise for a hypothetical problem. A real quality gate, rejecting bad rows into a side table instead of nulling them, is in the v2 backlog.

## 008 - Seniority is filtered in the pipeline, subject area is not

*2026-09-01*

**Context:** The goal is entry-level roles in a specific field, but `jobs` also feeds charts and a search UI. Of 175 raw records, 33 titles match the seniority pattern and only 11 of those are technical at all.

**Decision:** `jobs` filters on seniority only, using a case-insensitive regex over `title`. Subject area (data, software, marketing) is filtered at read time in the Streamlit app.

**Trade-off:** `jobs` holds rows that are irrelevant to my own search. Filtering on write is irreversible without reloading the table, and 11 rows is not enough to plot anything. A read-time filter also keeps the pipeline general instead of turning it into a personal alert script.

## 009 - Title is the seniority signal, job_types is not

*2026-09-01*

**Context:** `job_types` looks like the obvious field for this, but it is null or an empty array in 103 of 175 records, and the values that do exist are inconsistently cased at source: `Full time`, `Full Time`, `Full-time`, `Working student`, `Working Student`.

**Decision:** Match on `title` with `~*`, then subtract false positives with `!~* '(senior|principal|head of)'`.

**Trade-off:** Substring matching is blunt. `intern` matches `Senior Manager - Internal Audit`, which is why the exclusion exists: 34 matches become 33. The exclusion list is deliberately short. Adding `manager` to it removes 5 more rows, all of them legitimate juniors such as `(Junior) Finance Manager` and `Junior Artist Manager`. Every term added to the exclusion costs real records, so precision here is bought with recall.

## 010 - Geography is a read-time filter too

*2026-09-01*

**Context:** The project is scoped to Europe, but Arbeitnow returns jobs outside it. `Junior Data Engineer` appears for New York, Philadelphia and Sao Paulo.

**Decision:** Load everything into `jobs` and filter by country in the Streamlit app, defaulting to Europe.

**Trade-off:** The table's contents are wider than the project name suggests, which needs explaining. Same reasoning as 008: a write-time filter cannot be undone, and country is a user preference rather than part of the dataset's definition.

## 011 - content_hash normalisation is deliberately shallow

*2026-09-01*

**Context:** `unique (source, source_id)` does not catch everything. The same job is posted twice under different slugs, so it passes the raw-layer constraint. `Graduate Civil Engineer` is in the data twice.

**Decision:** A stored generated column, `md5` over `lower(trim(title)) || '|' || lower(trim(company)) || '|' || lower(coalesce(trim(location), ''))`, with `unique (content_hash)` and `on conflict do nothing`. Computed by the database so the rule cannot be skipped by a caller. 33 filtered rows become 32.

**Trade-off:** Lowercasing and trimming only catch formatting noise, not different spellings. These two rows survive as separate jobs and are almost certainly the same posting:

    Graduate Sales Executive at United Media | United Media | London, England, United Kingdom
    Graduate Sales Executive at United Media | Unitedmedia  | London

Widening the key would also merge rows that should stay apart: the same title at the same company in Berlin and in Muelheim are two real vacancies. Company-name normalisation and fuzzy matching are in the v2 backlog, where a second source makes cross-source dedup a real problem rather than a hypothetical one. Also worth noting: if `title` or `company` were ever null the hash would be null, and nulls do not collide under a unique constraint, so dedup would silently stop. Both are populated in all 175 current records.
## 012 - Listing lifecycle is a soft delete

*2026-09-02*

**Context:** A listing that has disappeared from the source must be distinguishable from one that is still on offer. Deleting the row is not an option: a single Arbeitnow call covers roughly an 18-hour window, so history cannot be re-fetched once it is gone.

**Decision:** `jobs` gains `first_seen_at`, `last_seen_at` and `is_active`, all `not null`. `refresh_jobs.sql` upserts with `on conflict (content_hash) do update set last_seen_at, is_active = true`, and deliberately leaves `first_seen_at` out of the `set` list so it is written once and never overwritten. A second statement in the same file sets `is_active = false` for rows not seen in the latest load. Nothing is deleted in either layer; `load_raw.py` moved from `do nothing` to `do update set last_seen_at = now()` so the raw layer records the last sighting without touching the stored payload.

Both timestamps propagate from `raw_jobs` (`fetched_at` into `first_seen_at`, `last_seen_at` into `last_seen_at`) rather than being `now()` at transform time. The question the column answers is when the source showed the listing, which is decided at load time; using `now()` would overstate it by however long passes before the transform runs.

**Trade-off:** Every query that wants current listings has to say so, and forgetting `where is_active` silently returns stale rows, so the Streamlit default has to be explicit. The table only ever grows. In exchange, `last_seen_at - first_seen_at` answers how long a vacancy stayed open, which no amount of later work can reconstruct from deleted rows.

Verified by simulating a dropped listing inside a rolled-back transaction: the flag flipped to `false`, the row survived, `first_seen_at` held at 2026-08-30, and re-appearance in the source set it back to `true`.

## 013 - is_active means "no longer in the source feed", not "closed"

*2026-09-02*

**Context:** One API call returns roughly 18 hours of postings (see `schema_notes.md`). A listing leaving that window says nothing about whether the vacancy was filled, and with a daily cron most rows will leave it within a day or two.

**Decision:** Keep the mechanism as it is and narrow the claim instead. `is_active = false` is documented, here and in the README, as "not present in the most recent fetch" rather than "closed".

**Trade-off:** The column name invites the stronger reading, so the documentation is doing real work. The alternative was a tolerance window - deactivate only after N days without a sighting - which produces a more useful list in the app but introduces an arbitrary constant that the data does not justify. Deferred to v2.

## 014 - Deactivation compares against raw_jobs, not jobs

*2026-09-02*

**Context:** The deactivation statement needs to know when the last load happened, in order to mark everything older than it.

**Decision:** `where last_seen_at < (select max(last_seen_at) from raw_jobs)`.

**Trade-off:** It reaches past `staged_jobs` into the raw table, which the transform otherwise does not touch. The reason is a failure mode of the obvious alternative: if a load returns rows of which none pass the seniority filter, no `jobs` row is refreshed, `max(last_seen_at)` over `jobs` stays a run behind, and the previous run's listings are wrongly left active for another day. `raw_jobs` answers "when did I last fetch" independently of any filter, which is the question actually being asked.

## 015 - The dedup key is repeated in the transform, deliberately

*2026-09-02*

**Context:** Changing `on conflict do nothing` to `do update` turned a silent skip into an error:

    ON CONFLICT DO UPDATE command cannot affect row a second time

Two source rows, `graduate-civil-engineer-296837` and `graduate-civil-engineer-140109`, share one `content_hash`, and a single statement cannot update the same target row twice. `do nothing` had been hiding this; `do update` surfaced it.

**Decision:** Deduplicate in the `select` with `distinct on` over the same three normalised expressions that build `content_hash` in 003, with `order by` on those expressions plus `fetched_at` so the earliest sighting deterministically wins.

**Trade-off:** The normalisation now exists in two files and can drift apart. Accepted because drift fails loudly - the same `CardinalityViolation` returns and the pipeline stops - rather than silently writing wrong data. The alternative was to keep `do nothing` and move the lifecycle update into a separate statement keyed on `(source, source_id)`; that avoids the repetition but gives `jobs` two competing notions of identity, and would leave a row stale if the source dropped the one slug that reached `jobs` while keeping its twin.

*Superseded in part by 018 (2026-10-11): the earliest sighting no longer wins. Only `first_seen_at` is still taken from it.*

## 016 - Configuration is read from the environment only

*2026-09-27*

**Context:** The Streamlit app read the connection string with `os.getenv("DATABASE_URL") or st.secrets["DATABASE_URL"]`. Without a `.env`, the right-hand side ran, and with no `secrets.toml` Streamlit raises `FileNotFoundError` on access. The app crashed with a traceback before reaching its own "DATABASE_URL not found" check, so that check was unreachable in the one case it existed for.

**Decision:** Drop the `st.secrets` fallback and use `os.getenv` alone. Streamlit Community Cloud exposes root-level secrets as environment variables, so the same line works on the laptop (`.env` via `load_dotenv`), on Streamlit Cloud (app secrets) and on GitHub Actions (repository secrets passed through `env:`). The loader scripts already worked this way.

**Trade-off:** The app now depends on a Streamlit behaviour that is documented but not visible in the code: a secret nested under a TOML section would not become an environment variable, and the app would report it as missing. In exchange there is one read path for configuration across all three environments, and a missing value fails with a clear message instead of a stack trace.

## 017 - The pipeline runs on an eight-hour schedule

*2026-10-08*

**Context:** Until 4 October the pipeline ran only when it was started by hand, and the gap between the last two manual runs was seven weeks. One Arbeitnow call returns a single page — 325 records in October — holding only the most recently posted listings, and `links.last` is `null`, so there is no way to page back to a date. A listing posted and closed between two runs is lost with no trace and no way to recover it. The lifecycle columns fail from the other direction: `first_seen_at`, `last_seen_at` and `is_active` only carry information when the same listing is seen at two separate times, so manual runs gave them a resolution of weeks rather than hours.

**Decision:** Schedule the workflow with `cron: '0 */8 * * *'` — 00:00, 08:00 and 16:00 UTC — and keep `workflow_dispatch` beside it so a run can be forced without waiting for a slot. Eight hours was set against the measured width of one call's window: about 18 hours on 17 August and 14 hours on 27 September. A daily run would drop 6 to 10 hours of listings every day. A twelve-hourly run leaves two hours of margin against the narrower measurement, and GitHub's scheduling delays are larger than that. Sufficiency is read from the `Updated` count `load_raw.py` prints on every run: `Inserted + Updated` equals the page size exactly, so `Updated` is literally how much of this page the previous run had already seen, and any non-zero value means consecutive fetches overlapped with nothing falling between them.

**Trade-off:** The eight hours are nominal, not actual. Across the first ten scheduled runs GitHub started them between 1 and 7 hours late, skipped the 08:00 slot on 5 October altogether, and produced real intervals ranging from 5h44m to 12h48m. Overlap survived all of them — the lowest `Updated` was 71 of 325 — so no interval lost data, but the margin is narrower than the schedule implies: at the midweek posting rate (254 new records across 10h05m, roughly 25 an hour) a 325-record page turns over in about 13 hours, and the widest observed gap was 12h48m. The schedule therefore relies on GitHub's delay staying under roughly four hours, which this repository does not control. Nothing watches for the failure either. A run that fetches an entirely fresh page still exits 0 and still shows green; the only signal is `Updated` falling toward zero in a log no one reads, which is what the `pipeline_runs` table in the v2 backlog is for. Three runs a day cost about four minutes of Actions time, so tightening the schedule is cheap if those numbers start to drop.

**Addendum, 2026-11-19 — moved to six hours:** The thinning this entry predicted happened. In early November the page shrank to 300 records, and GitHub skipped more slots: on several days only two of the three runs started. After a 13h36m gap (5 November 16:19 to 6 November 05:55 UTC) `Updated` fell to 40, and after a 13h19m gap (17 November 17:29 to 18 November 06:48 UTC) to 16 of 300, one late run away from zero. The cron is now `'0 */6 * * *'` (00:00, 06:00, 12:00 and 18:00 UTC). A skipped slot now leaves a nominal 12-hour gap instead of 16, back inside the window one call covers. The extra run costs roughly one to two minutes of Actions time a day. The monitoring gap described above is unchanged: whether the fix works is still read from a log by hand.

**Addendum, 2026-11-23 — moved off the hour:** Six hours did not mean four runs a day. From 19 to 23 November GitHub started 2.8 scheduled runs a day on average instead of 4: gaps averaged 8.5 hours and reached 13.4. On 23 November the 06:00 slot did not run at all. GitHub's documentation names the start of every hour as the time of highest load, when scheduled runs are delayed and, under enough load, dropped. The cron is now `'23 */6 * * *'` (00:23, 06:23, 12:23 and 18:23 UTC). Whether this reduces skipped slots is not yet measured. Pagination (v2 backlog) is still the only fix that removes the dependence on GitHub's schedule.

**Addendum, 2026-11-30 — superseded by 021:** Minute 23 did not help. From 23 to 29 November GitHub started about two runs a day instead of four, the longest gap was about 15 hours and `Updated` fell to 19 of 300. The same week showed that `Updated` above zero never proved that nothing was missed, and the pipeline now fetches every page (021). The schedule no longer decides whether listings are missed, only how fresh the data is. The cron stays at `'23 */6 * * *'`.

## 018 - The newest duplicate represents a listing

*2026-10-11*

**Context:** Decision 015 deduplicated with `distinct on ... order by fetched_at`, so the earliest twin in a content group became the `jobs` row and every column came from it, `last_seen_at` and `url` included. While the pipeline ran by hand this was invisible. Once the eight-hourly schedule (017) started catching reposts, twins accumulated: 9 of 341 junior groups on 8 October, 70 of 476 on 11 October. Two failures followed from the same cause. The deactivation rule (014) read the earliest twin's `last_seen_at`, which stops advancing as soon as the source drops that slug, so a listing whose newer twin was in the latest load was flagged inactive: the dashboard showed 13 active listings while 34 were live. And the listings it did show linked to the earliest slug: 21 of the 34 active rows pointed at a slug the source no longer returned. The case checked by hand was Auterion's "Electronics Engineering Intern" in Zurich, first posted as `...-481190` on 5 October and reposted as `...-266422` on 10 October; the old URL answered HTTP 410, the new one 200.

**Decision:** Decide per column which twin answers its question, rather than taking every column from one row. `distinct on` now orders by `last_seen_at desc`, so the most recently seen twin supplies identity and presentation columns (`source_id`, `url`, `tags` and the rest). `first_seen_at` is the exception: it is `min(fetched_at) over (partition by ...)` across the same three expressions, so it still records the first sighting of any twin. `last_seen_at` is `max(last_seen_at) over` the same partition; with the new ordering this equals the chosen row's value, but stating it keeps the column correct independently of the sort. Postgres evaluates window functions before `distinct on`, which is what lets the chosen row carry group-wide values. `on conflict` now updates `source_id` and `url` alongside `last_seen_at` and `is_active`, so rows already in `jobs` move to the live posting; `first_seen_at` stays out of the `set` list, as in 012.

**Trade-off:** `source_id` in `jobs` is no longer stable: it follows whichever slug is current, so it cannot serve as a durable reference to a listing. Identity is `content_hash` (or `id`). A row's `source_id` can also differ from the `raw_jobs` row its `first_seen_at` came from, which is correct but has to be understood by anyone joining the two tables. When two twins both appear in the latest load they tie on `last_seen_at` and Postgres breaks the tie arbitrarily; both links are live so the choice is harmless, but the output is not strictly deterministic, and adding `fetched_at desc` as a second sort key would fix that.

Verified after the change with the expected values written down first: 34 active rows, 0 active rows linking to a slug absent from the latest load, and the Auterion row carrying `...-266422` with `first_seen_at` still on 5 October.

The failure was predictable from 015's own text, whose trade-off rejects an alternative because it "would leave a row stale if the source dropped the one slug that reached `jobs` while keeping its twin". The chosen design had the same flaw through a different column, and nobody checked. The lesson kept from this: when a trade-off names a failure mode for the rejected option, test the chosen option against it too.

## 019 - "intern" is matched as a whole word

*2026-11-23*

**Context:** Decision 009 matched seniority keywords as substrings and named the cost: `intern` also matches `Internal Audit`. The `senior|principal|head of` exclusion only removed the case that was visible in a 175-record sample. With three months of data the leak was measurable. Of 2,142 rows in `jobs`, 93 matched no seniority keyword other than `intern` inside a longer word: `internal`, `international`, the French `interne`, the German `interner`. Examples: "Director of Internal Audit", "Internal Communications Manager", "Sr. Director - International Markets". 2 of the 34 active rows were among them, one of them at the top of the dashboard.

**Decision:** Match `intern` as a whole word with Postgres word boundaries: `\mintern(s|ship|ships)?\M`. This keeps "Intern", "Interns", "Internship" and forms like "Intern-" or "intern -", and drops the longer words. The other keywords stay substrings on purpose, because `praktik` has to match both "Praktikant" and "Praktikum". `refresh_jobs.sql` only inserts and updates, so the rows that were already in `jobs` would have stayed there. `sql/005_remove_intern_false_positives.sql` deletes them once. It is safe to re-run.

**Trade-off:** This is the first time rows are deleted from `jobs`, against the soft-delete rule (012). That rule protects data the source no longer serves. These rows never met the definition of the table, and every one of them is still in `raw_jobs`, so `jobs` can be rebuilt from there. The cleanup repeats the filter pattern, so the two files must change together. A title-only filter is still blunt: "International Junior Consultant" stays because of `junior`, which is correct, but a listing that says "internship" only in its description is still missed.

Verified with the expected values written down first: `jobs` 2,142 → 2,049, active 34 → 32, `staged_jobs` groups under the new pattern 2,049. Running `refresh_jobs.sql` and then the cleanup a second time changed nothing. `raw_jobs` stayed at 25,180.

## 020 - A scheduled browser visit keeps the dashboard awake

*2026-11-23*

**Context:** Streamlit Community Cloud puts an app to sleep after 12 hours without visitors. A sleeping app opens on a wake-up screen, and after the click it takes 30 to 60 seconds to start. The dashboard link is meant for a CV, and someone opening it once may not wait. There is no paid tier that keeps a Community Cloud app awake, and forum reports say scheduled empty commits do not prevent sleep. The scheduling data from 017 also applies here: on the six-hour pipeline schedule the real gap between two runs reached 13h22m on 20 November, longer than the 12-hour sleep limit.

**Decision:** A separate workflow, `keepalive.yml`, runs every three hours at minute 17. `src/keepalive.py` opens the app in headless Chromium with Playwright. If the wake button is visible it clicks it. It then waits up to five minutes for the caption under the table ("N active listings") inside the app's iframe. The caption only renders after the app has queried the database, so a green run means the whole dashboard works, not only that the page answered. If the caption never appears, the job fails. The job is separate from the pipeline: it gets no `DATABASE_URL`, its token is read-only, and a failed wake does not turn the pipeline red. Three hours leaves room for three skipped slots before the 12-hour limit. Minute 17 avoids the start of the hour, when GitHub delays scheduled runs the most.

**Trade-off:** The script depends on details of Streamlit's page: the button text, the `/~/+/` iframe path and the caption text. If any of them change, the job fails. That is acceptable, because a red run is also the only alert that the dashboard broke. Streamlit does not document whether a headless visit counts as traffic. Each run logs `status=awake` or `status=woken`, so this can be measured: if visits count, `woken` should appear only after gaps longer than 12 hours. Streamlit's terms on automated visits were not checked. The cost is about one minute per run, eight runs a day, which fits the free quota of a private repository. If the measurement shows the app still falls asleep, the fallback is hosting the dashboard on a small server of my own.

Verified before the first scheduled run. Local tests: a fake sleeping page was clicked and loaded in 5 s; a page that never loads failed after the timeout with exit code 1; the live app was found awake in 9 s. First run on GitHub (23 November, 13:42 UTC, started by hand): `status=awake`, 7 s, 52 s for the whole job.

**Addendum, 2026-11-23 — every two hours:** The same day, the pipeline data in the 017 addendum showed that GitHub runs only about two thirds of scheduled slots. At three hours, a 12-hour gap needed three or four missed runs in a row, which is unlikely but possible. The keep-alive cron is now `'17 */2 * * *'`, so five runs in a row would have to be missed. The cost is about 360 minutes of Actions time a month, still inside the free quota of a private repository. The measurement still works: at this frequency, a `woken` status points almost certainly to headless visits not counting as traffic.

## 021 - Every run fetches every page

*2026-11-30*

**Context:** Decision 017 assumed the API had no way to page back and that one call returned the newest listings. Both were wrong. On 29 November the API answered `?page=2`, `?page=3` and further, up to about 30 pages and about seven days back (4,724 listings). Page 1 is also not simply "the newest 300": it looks like a mix of several lists with different depths. So `Updated` above zero only showed that two runs overlapped somewhere, not that nothing fell between them. The measurement made the loss visible: of the 4,455 listings the API still served that were older than the last fetch, 1,671 were not in `raw_jobs`, and 183 of 464 junior listings were missing. In the same week GitHub ran the pipeline about twice a day instead of four times, with gaps up to about 15 hours (017, addendum of 30 November). Pagination was in the v2 backlog. It moved into v1 because the README claimed a limitation that did not exist and the pipeline was losing data it could have fetched.

**Decision:** `src/ingest.py` follows `links.next` until it is `null`, with a two-second pause between pages, and writes all pages into one raw file. If it is still getting a `next` link after 60 pages, it stops with an error instead of saving a partial fetch: a red run is better than a silent half load. `src/load_raw.py` removes repeated slugs before writing, because the same listing can appear on two pages, and one `insert ... on conflict do update` statement cannot touch the same row twice. It writes with `execute_values` (1,000 rows per statement) instead of `executemany`, which made one round trip to Neon per row. The schedule stays at six hours. It now decides how fresh the data is, not whether listings are missed.

**Trade-off:** `is_active` now means "in the API's current window, about seven days", not "on the first page". The dashboard went from 33 to 532 active listings. That is closer to what is really open. Whether the API drops a listing as soon as it is closed, or keeps it until it ages out, is not known. `Updated` is no longer a sign of overlap: with seven days of listings on every fetch it is always large. A missed listing now needs a gap of several days, and the usual failures are loud: an HTTP error or the page cap fails the run. The silent failure that remains is the API itself changing, for example serving fewer pages. Nothing checks for that yet (plan step 7b, `pipeline_runs`). A run is longer: about 30 API calls instead of one, 73 seconds for the fetch and 10 seconds for the load measured locally, inside the workflow's 10-minute limit. The API's rate limits were not checked. About 30 calls four times a day, with pauses, is light, and a 429 response would fail the run instead of saving a partial fetch. Storage grows faster at first: the first full fetch added 2,254 missing listings and about 11 MB (149 → 160 MB, Neon free tier limit 1 GB). After that, only listings that are really new are inserted, so growth should go back toward the earlier rate. This has to be measured.

The 211 repeated slugs on 30 November (about 4% of 5,688) come either from the list shifting while the pages are fetched or from pages overlapping by design. The cause was not checked, and the loader handles both.

Verified on 30 November with the expected values computed from the raw file before the load: 28 pages, 5,688 listings, 5,477 unique slugs, `Inserted` 2,254, `Updated` 3,223, and both matched. `jobs` 2,268 → 2,468, active 33 → 532 (the Python version of the filter predicted about 535; it uses `\b` where Postgres uses `\m` and `\M`). Loading the same file a second time gave `Inserted` 0, `Updated` 5,477 and changed no counts.

**Addendum, 2026-11-30 — rate limit:** The first paginated run on GitHub failed with `429 Too Many Requests` on page 15, after about 30 seconds. The fetch stopped before writing a file, so nothing reached the database. The API reports `X-RateLimit-Limit: 50`; the window is not stated, and a minute is the likely one. Fifteen requests should not reach that, so the runner's IP is probably shared with other traffic to the same API. This was not verified. `ingest.py` now waits for `Retry-After` (60 seconds if the header is missing) and retries the same page, up to three times, before failing. The retry path was tested with fake responses: one 429, a 429 without the header, and four 429s in a row, which fails the run as intended. The next run on GitHub was green without any 429: 28 pages, 5,718 listings, 5,571 unique, `Inserted` 76, `Updated` 5,495, active 529, about two minutes for the whole job. Whether 429s come back, and how often, is read from the log line `Page N: 429 ...`.
