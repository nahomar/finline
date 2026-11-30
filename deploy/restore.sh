#!/usr/bin/env bash
# Restore one encrypted backup into a database (docs/RUNBOOK.md, "Restore a backup").
#
#   restore.sh <backup file> <target database>
#
# Needs the private key: BACKUP_AGE_IDENTITY (an age identity file) for .age, or a gpg key in the keyring for .gpg.
# PGHOST PGPORT PGUSER PGPASSWORD name a role that may create and fill the target database.
# The target is created if it does not exist. It never restores into the live database unless FORCE_LIVE=1.
set -euo pipefail
file="${1:?give the backup file}"; target="${2:?give the target database}"
if [ "$target" = "finline" ] && [ "${FORCE_LIVE:-0}" != "1" ]; then
  echo "Refusing to restore over the live database. Restore into another name, check it, then switch (RUNBOOK)." >&2; exit 2
fi
case "$file" in
  *.age) : "${BACKUP_AGE_IDENTITY:?set BACKUP_AGE_IDENTITY: the private key file}"; decrypt=(age -d -i "$BACKUP_AGE_IDENTITY" "$file") ;;
  *.gpg) decrypt=(gpg --batch --decrypt "$file") ;;
  *) echo "Unknown backup type: $file" >&2; exit 2 ;;
esac
psql -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname = '$target'" | grep -q 1 || createdb "$target"
"${decrypt[@]}" | pg_restore --no-owner --clean --if-exists --exit-on-error -d "$target"
echo "restored $file into $target"
