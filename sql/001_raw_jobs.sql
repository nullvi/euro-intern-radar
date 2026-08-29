create table if not exists raw_jobs (
    id bigint generated always as identity primary key,
    source text not null,
    source_id text not null,
    fetched_at timestamptz not null default now(),
    payload jsonb not null,
    unique (source, source_id)
);
