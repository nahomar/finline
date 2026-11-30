#!/usr/bin/env bash
# Makes this site's empty PostgreSQL a streaming standby of the primary at the other site.
# Run it once at the second site, before PostgreSQL first starts there (deploy/second-site.md, step 4):
#
#   docker compose -f deploy/compose.yml -f deploy/compose.standby.yml --env-file deploy/site.env \
#     run --rm --no-deps --entrypoint bash postgres /deploy/postgres/standby-init.sh
#
# It copies the primary with pg_basebackup over TLS, creates a replication slot on the primary so it keeps
# the changes this standby has not received yet, and writes the settings that make PostgreSQL start as a standby.
# It refuses to touch a data folder that already holds a database.
set -euo pipefail

: "${PRIMARY_HOST:?set PRIMARY_HOST (the private address of the other site) in site.env}"
: "${REPLICATION_PASSWORD:?set REPLICATION_PASSWORD in site.env}"
PRIMARY_PORT="${PRIMARY_PORT:-5432}"
SLOT="${REPLICATION_SLOT:-site_b}"
SSLMODE="${REPLICATION_SSLMODE:-verify-full}"
PGDATA="${PGDATA:-/var/lib/postgresql/data}"
ROOT_CERT=/etc/postgresql/tls/root.crt

if [ -z "$SLOT" ] || [ -n "$(printf '%s' "$SLOT" | tr -d 'a-z0-9_')" ]; then
	echo "REPLICATION_SLOT must be lower-case letters, digits and _." >&2; exit 1
fi
case "$REPLICATION_PASSWORD" in (*[!A-Za-z0-9]*) echo "REPLICATION_PASSWORD must be letters and digits only." >&2; exit 1;; esac
if [ "$SSLMODE" = disable ] || [ "$SSLMODE" = allow ] || [ "$SSLMODE" = prefer ]; then
	echo "REPLICATION_SSLMODE=$SSLMODE would let the copy cross between sites unencrypted. Use verify-full." >&2
	exit 1
fi
if [ -s "$PGDATA/PG_VERSION" ]; then
	echo "$PGDATA already holds a database. Refusing. To rebuild this standby, keep a copy of the old" >&2
	echo "volume for any investigation, then remove it (deploy/second-site.md, 'Bring the old primary back')." >&2
	exit 1
fi

ssl="sslmode=$SSLMODE"
if [ "$SSLMODE" = verify-ca ] || [ "$SSLMODE" = verify-full ]; then
	ssl="$ssl sslrootcert=$ROOT_CERT"
fi
conninfo="host=$PRIMARY_HOST port=$PRIMARY_PORT user=replicator $ssl application_name=$SLOT"

mkdir -p "$PGDATA"
chown postgres:postgres "$PGDATA"
chmod 700 "$PGDATA"

echo "Copying the primary at $PRIMARY_HOST:$PRIMARY_PORT (slot $SLOT). This can take a while."
gosu postgres env PGPASSWORD="$REPLICATION_PASSWORD" pg_basebackup \
	--dbname="$conninfo" --pgdata="$PGDATA" \
	--wal-method=stream --checkpoint=fast --progress \
	--slot="$SLOT" --create-slot

# Start as a standby, streaming from the primary through the slot.
gosu postgres touch "$PGDATA/standby.signal"
gosu postgres tee -a "$PGDATA/postgresql.auto.conf" >/dev/null <<EOF
# Written by deploy/postgres/standby-init.sh
primary_conninfo = '$conninfo password=$REPLICATION_PASSWORD'
primary_slot_name = '$SLOT'
EOF
chmod 600 "$PGDATA/postgresql.auto.conf"

echo "Done. Start PostgreSQL at this site; it will follow the primary. Check with:"
echo "  docker compose ... exec -u postgres postgres psql -c 'SELECT status, sender_host FROM pg_stat_wal_receiver;'"
