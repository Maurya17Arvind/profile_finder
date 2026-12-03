#!/bin/sh
# Runs once, when the Postgres container initialises an empty data directory.
#
# Creates the restricted runtime role used by the API and workers. It is NOT a superuser
# and does NOT have BYPASSRLS, so Row-Level Security applies to it. Migrations run as the
# schema owner (POSTGRES_USER). The password comes from APP_DB_PASSWORD; the default is
# for local development only.
set -eu

psql -v ON_ERROR_STOP=1 \
     --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
     -v app_password="${APP_DB_PASSWORD:-profilefinder_app}" \
     -v db_name="$POSTGRES_DB" <<'SQL'
SELECT format(
  'CREATE ROLE profilefinder_app LOGIN PASSWORD %L NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE',
  :'app_password'
)
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'profilefinder_app')
\gexec

GRANT CONNECT ON DATABASE :"db_name" TO profilefinder_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO profilefinder_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO profilefinder_app;
SQL
