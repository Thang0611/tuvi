-- Once per fresh tuvi database, as the cluster administrator.
-- Provision login credentials separately through the environment.
BEGIN;
DO $$
BEGIN
    IF current_database() <> 'tuvi' THEN
        RAISE EXCEPTION 'Expected database tuvi';
    END IF;
END $$;

CREATE ROLE tuvi_migrator LOGIN;
CREATE ROLE tuvi_api LOGIN;
CREATE ROLE tuvi_worker LOGIN;
CREATE ROLE tuvi_backup LOGIN;

REVOKE ALL ON DATABASE tuvi FROM PUBLIC;
GRANT CONNECT ON DATABASE tuvi TO tuvi_migrator, tuvi_api, tuvi_worker, tuvi_backup;
REVOKE ALL ON SCHEMA public FROM PUBLIC;
CREATE SCHEMA tuvi AUTHORIZATION tuvi_migrator;
REVOKE ALL ON SCHEMA tuvi FROM PUBLIC;
\ir crypto.sql
ALTER ROLE tuvi_migrator SET log_parameter_max_length = 0;
ALTER ROLE tuvi_migrator SET log_parameter_max_length_on_error = 0;
ALTER ROLE tuvi_api SET log_parameter_max_length = 0;
ALTER ROLE tuvi_api SET log_parameter_max_length_on_error = 0;
ALTER ROLE tuvi_worker SET log_parameter_max_length = 0;
ALTER ROLE tuvi_worker SET log_parameter_max_length_on_error = 0;
COMMIT;
