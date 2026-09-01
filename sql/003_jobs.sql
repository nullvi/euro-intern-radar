create table if not exists jobs (
    id bigint generated always as identity primary key,
    source text not null,
    source_id text not null,
    title text,
    company text,
    location text,
    url text,
    remote boolean,
    created_at timestamptz,
    tags text[],
    job_types text[],
    content_hash text generated always as (
        md5 (
            lower(trim(title)) || '|' || lower(trim(company)) || '|' || lower(coalesce(trim(location), ''))
            )
    ) stored,
    unique (content_hash)
);
