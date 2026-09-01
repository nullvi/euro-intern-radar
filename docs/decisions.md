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
