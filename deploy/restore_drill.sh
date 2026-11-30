#!/usr/bin/env bash
# The weekly restore drill (docs/RUNBOOK.md): restore the newest backup into a scratch database, check that the
# audit chain in it is intact and matches a head copied off the server, then drop the scratch database.
# A backup that cannot be restored and checked is not a backup. Exits non-zero on any failure.
set -euo pipefail
: "${BACKUP_DIR:?}"
newest="$(ls -1t "$BACKUP_DIR"/finline-*.dump.* 2>/dev/null | head -1 || true)"
[ -n "$newest" ] || { echo "No backup to drill." >&2; exit 1; }
scratch="finline_drill_$(date -u +%Y%m%d%H%M%S)"
cleanup() { dropdb --if-exists "$scratch" >/dev/null 2>&1 || true; }
trap cleanup EXIT
bash "$(dirname "$0")/restore.sh" "$newest" "$scratch"
db="postgresql://${PGUSER}:${PGPASSWORD}@${PGHOST}:${PGPORT:-5432}/${scratch}"
status=0
python "$(dirname "$0")/drill_verify.py" "$db" || status=$?
if [ -n "${METRICS_TEXTFILE_DIR:-}" ]; then
  tmp="$METRICS_TEXTFILE_DIR/.finline_drill.prom.tmp"
  { echo "# HELP finline_restore_drill_ok 1 if the last restore drill restored the newest backup and its audit chain checked."
    echo "# TYPE finline_restore_drill_ok gauge"
    echo "finline_restore_drill_ok $([ $status -eq 0 ] && echo 1 || echo 0)"
    echo "# HELP finline_restore_drill_timestamp_seconds When the last restore drill ran."
    echo "# TYPE finline_restore_drill_timestamp_seconds gauge"
    echo "finline_restore_drill_timestamp_seconds $(date -u +%s)"; } > "$tmp"
  mv "$tmp" "$METRICS_TEXTFILE_DIR/finline_drill.prom"
fi
[ $status -eq 0 ] && echo "drill passed: $newest" || echo "DRILL FAILED: $newest" >&2
exit $status
