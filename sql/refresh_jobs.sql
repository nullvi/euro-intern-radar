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
    job_types
)
select 
    source,
    source_id,
    title,
    company,
    location,
    url,
    remote,
    created_at,
    tags,
    job_types
from staged_jobs
where title ~* '(intern|praktik|werkstudent|working student|junior|trainee|graduate|entry.level|absolvent|berufseinstieg|einsteiger|thesis|abschlussarbeit)'
and title !~* '(senior|principal|head of)'
on conflict (content_hash) do nothing;