-- one-off cleanup for decision 019, safe to re-run
-- refresh_jobs.sql only inserts and updates, so rows that entered jobs through the
-- old substring match ('intern' inside 'internal', 'international', 'interne')
-- stay there until they are removed here. raw_jobs is untouched.
-- the pattern below must match the one in refresh_jobs.sql
delete from jobs
where not (
    title ~* '(\mintern(s|ship|ships)?\M|praktik|werkstudent|working student|junior|trainee|graduate|entry.level|absolvent|berufseinstieg|einsteiger|thesis|abschlussarbeit)'
    and title !~* '(senior|principal|head of)'
);
