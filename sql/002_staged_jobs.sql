create or replace view staged_jobs as
select
    source,
    source_id,
    fetched_at,
    payload->>'title' as title,
    payload->>'company_name' as company,
    payload->>'location' as location,
    payload->>'url' as url,
    payload->>'description' as description,
    (payload->>'remote')::boolean as remote,
    to_timestamp((payload->>'created_at')::bigint) as created_at,
    case when jsonb_typeof(payload->'tags') = 'array'
        then array(select jsonb_array_elements_text(payload->'tags'))
    end as tags,
    case when jsonb_typeof(payload->'job_types') = 'array'
        then array(select jsonb_array_elements_text(payload->'job_types'))
    end as job_types,
    last_seen_at
from raw_jobs;