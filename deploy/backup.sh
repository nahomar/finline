#!/usr/bin/env bash
# One encrypted backup of the FINline database, then old ones removed. Run by the backup service in
# deploy/compose.yml every BACKUP_EVERY_SECONDS, or by hand (docs/RUNBOOK.md, "Take a backup").
#
#   PGHOST PGPORT PGDATABASE PGUSER PGPASSWORD   the database (the read-only "backup" role)
#   BACKUP_DIR                                   where backups go
#   BACKUP_ENCRYPTION=age|gpg                    age (default) with BACKUP_AGE_RECIPIENTS ("age1..." keys, comma separated)
#                                                or gpg with BACKUP_GPG_RECIPIENT_FILE (a public key file)
#   BACKUP_KEEP_DAYS, BACKUP_KEEP_MIN            remove backups older than this, but always keep the newest MIN
#   SITE_NAME, METRICS_TEXTFILE_DIR              for the file name and the finline_backup_* metrics
#
# A backup is never written unencrypted: pg_dump streams straight into age or gpg.
set -euo pipefail
: "${BACKUP_DIR:?}" "${PGDATABASE:?}"
enc="${BACKUP_ENCRYPTION:-age}"
stamp="$(date -u +%Y%m%dT%H%M%SZ)"
name="finline-${SITE_NAME:-a}-${stamp}.dump"
mkdir -p "$BACKUP_DIR"
umask 077
case "$enc" in
  age)
    : "${BACKUP_AGE_RECIPIENTS:?set BACKUP_AGE_RECIPIENTS: the public key(s) of whoever may restore}"
    args=(); IFS=',' read -ra keys <<< "$BACKUP_AGE_RECIPIENTS"
    for k in "${keys[@]}"; do args+=(-r "$k"); done
    out="$BACKUP_DIR/$name.age"
    pg_dump --format=custom --no-owner | age "${args[@]}" -o "$out.part" ;;
  gpg)
    : "${BACKUP_GPG_RECIPIENT_FILE:?set BACKUP_GPG_RECIPIENT_FILE: a public key file}"
    out="$BACKUP_DIR/$name.gpg"
    pg_dump --format=custom --no-owner | gpg --batch --yes --trust-model always --recipient-file "$BACKUP_GPG_RECIPIENT_FILE" \
      --encrypt -o "$out.part" ;;
  *) echo "BACKUP_ENCRYPTION must be age or gpg." >&2; exit 2 ;;
esac
mv "$out.part" "$out"
bytes=$(wc -c < "$out")
[ "$bytes" -gt 100 ] || { echo "The backup is too small to be real: $out" >&2; exit 1; }
echo "backup written: $out ($bytes bytes)"

# Keep the newest BACKUP_KEEP_MIN whatever their age; remove the rest once older than BACKUP_KEEP_DAYS.
keep_min="${BACKUP_KEEP_MIN:-3}"; keep_days="${BACKUP_KEEP_DAYS:-14}"
mapfile -t all < <(ls -1t "$BACKUP_DIR"/finline-*.dump.* 2>/dev/null || true)
for f in "${all[@]:$keep_min}"; do
  if [ -n "$(find "$f" -mtime +"$keep_days" -print)" ]; then rm -f -- "$f"; echo "removed old backup: $f"; fi
done

if [ -n "${METRICS_TEXTFILE_DIR:-}" ]; then
  tmp="$METRICS_TEXTFILE_DIR/.finline_backup.prom.tmp"
  {
    echo "# HELP finline_backup_last_success_timestamp_seconds When the last backup was written."
    echo "# TYPE finline_backup_last_success_timestamp_seconds gauge"
    echo "finline_backup_last_success_timestamp_seconds $(date -u +%s)"
    echo "# HELP finline_backup_last_size_bytes Size of the last backup."
    echo "# TYPE finline_backup_last_size_bytes gauge"
    echo "finline_backup_last_size_bytes $bytes"
  } > "$tmp"
  mv "$tmp" "$METRICS_TEXTFILE_DIR/finline_backup.prom"
fi
