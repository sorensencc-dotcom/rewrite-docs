-- Initialize CIC databases. The image already creates POSTGRES_DB and its owner, POSTGRES_USER.
-- Postgres has no CREATE DATABASE IF NOT EXISTS, so \gexec runs the statement only when needed.
SELECT 'CREATE DATABASE ' || name
FROM (VALUES ('cic'), ('cic_lineage'), ('cic_agents')) AS wanted(name)
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = wanted.name)
\gexec
