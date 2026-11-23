insert into jobs (
    source,
    source_id,
    title,
    company,
    location,
    url,
    remote,
    created_at,
    tags,
    job_types,
    first_seen_at,
    last_seen_at
)
select distinct on (
    lower(trim(title)),
    lower(trim(company)),
    lower(coalesce(trim(location), ''))
)
    source,
    source_id,
    title,
    company,
    location,
    url,
    remote,
    created_at,
    tags,
    job_types,
    min(fetched_at) over (partition by lower(trim(title)), lower(trim(company)), lower(coalesce(trim(location), ''))),
    max(last_seen_at) over (partition by lower(trim(title)), lower(trim(company)), lower(coalesce(trim(location), '')))
from staged_jobs
where title ~* '(\mintern(s|ship|ships)?\M|praktik|werkstudent|working student|junior|trainee|graduate|entry.level|absolvent|berufseinstieg|einsteiger|thesis|abschlussarbeit)'
and title !~* '(senior|principal|head of)'
order by
    lower(trim(title)),
    lower(trim(company)),
    lower(coalesce(trim(location), '')),
    last_seen_at DESC
on conflict (content_hash) do update
set last_seen_at = excluded.last_seen_at,
    source_id = excluded.source_id,
    url = excluded.url,
    is_active = true;

update jobs
set is_active = false
where last_seen_at < (select max(last_seen_at) from raw_jobs);
