#!/usr/bin/env bash
# Runs once, on the first start of an empty database (the postgres image's docker-entrypoint-initdb.d).
# Makes one role per job, each with only what it needs:
#   finline     the service and the hourly jobs; owns the finline database and its tables
#   backup      reads every table, for pg_dump (pg_read_all_data); writes nothing
#   monitor     reads statistics only (pg_monitor), for postgres-exporter
#   replicator  streams changes to the second site's standby; reads no tables
# Passwords come from the environment (deploy/site.env through compose.yml), never from this file.
# A standby never runs this: it gets the roles from the primary.
set -euo pipefail

for name in FINLINE_DB_PASSWORD BACKUP_DB_PASSWORD MONITOR_DB_PASSWORD REPLICATION_PASSWORD; do
	if [ -z "${!name:-}" ]; then
		echo "10-roles.sh: $name is empty. Set it in deploy/site.env." >&2
		exit 1
	fi
done

psql -v ON_ERROR_STOP=1 --no-psqlrc --username "${POSTGRES_USER:-postgres}" --dbname "${POSTGRES_DB:-finline}" \
	-v app_pw="$FINLINE_DB_PASSWORD" -v backup_pw="$BACKUP_DB_PASSWORD" \
	-v monitor_pw="$MONITOR_DB_PASSWORD" -v repl_pw="$REPLICATION_PASSWORD" <<'SQL'
CREATE ROLE finline LOGIN PASSWORD :'app_pw';
CREATE ROLE backup LOGIN PASSWORD :'backup_pw' IN ROLE pg_read_all_data;
CREATE ROLE monitor LOGIN PASSWORD :'monitor_pw' IN ROLE pg_monitor;
CREATE ROLE replicator LOGIN REPLICATION PASSWORD :'repl_pw';

-- The service creates its own tables on first start, so it owns the database and its public schema.
ALTER DATABASE finline OWNER TO finline;
ALTER SCHEMA public OWNER TO finline;
REVOKE ALL ON DATABASE finline FROM PUBLIC;
GRANT CONNECT ON DATABASE finline TO backup, monitor;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
SQL

echo "10-roles.sh: roles finline, backup, monitor and replicator are ready."
