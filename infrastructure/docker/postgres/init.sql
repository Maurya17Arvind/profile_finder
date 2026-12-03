-- Runs once when the Postgres container initialises its data directory.
-- Creates the restricted runtime role used by the API and workers. It is NOT a
-- superuser and does NOT have BYPASSRLS, so Row-Level Security applies to it.
-- The password here is for local development only; production uses a managed secret.
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'profilefinder_app') THEN
        CREATE ROLE profilefinder_app LOGIN PASSWORD 'profilefinder_app' NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE;
    END IF;
END
$$;

GRANT CONNECT ON DATABASE profilefinder TO profilefinder_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO profilefinder_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO profilefinder_app;
