-- bir kez calistirilir, backfill tekrar calistirilabilir degil
alter table raw_jobs
    add column if not exists last_seen_at timestamptz not null default now();

alter table jobs
    add column if not exists first_seen_at timestamptz not null default now(),
    add column if not exists last_seen_at timestamptz not null default now(),
    add column if not exists is_active boolean not null default true;

update raw_jobs rj set last_seen_at = fetched_at;

update jobs j
set
    first_seen_at = rj.fetched_at,
    last_seen_at = rj.fetched_at
from raw_jobs rj
where
    j.source = rj.source and
    j.source_id = rj.source_id;
