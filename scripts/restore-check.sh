#!/bin/sh
# TankIQ restore test: proves the newest backup can actually be restored.
# A backup that has never been restored is only a hope.
#
#   docker compose exec backup sh /scripts/backup.sh --once     # fresh backup
#   docker compose exec backup sh /scripts/restore-check.sh     # restore test
#
# Restores the newest /backups/tankiq-*.dump into a scratch database on the
# same PostgreSQL server, compares it with the live database (migration
# version, number of users and of entries) and drops the scratch database.
# The live database is only read. Exits non-zero on any difference, so CI can
# run it. Take a fresh backup first: changes made after the backup show up
# as differences.
set -eu

SCRATCH=tankiq_restore_check
LIVE="${PGDATABASE:-tankiq}"

latest=$(ls -1 /backups/tankiq-*.dump 2>/dev/null | sort | tail -n 1)
if [ -z "$latest" ]; then
  echo "No backup found in /backups." >&2
  exit 1
fi
echo "Restoring $latest into $SCRATCH ..."

dropdb --if-exists "$SCRATCH"
createdb "$SCRATCH"
trap 'dropdb --if-exists "$SCRATCH"' EXIT
pg_restore --no-owner --no-privileges --exit-on-error --dbname="$SCRATCH" "$latest"

query() {  # database, SQL -> single value
  psql --dbname="$1" --tuples-only --no-align --command="$2"
}

status=0
for check in \
  "migration version|SELECT version_num FROM alembic_version" \
  "users|SELECT count(*) FROM users" \
  "fuel entries|SELECT count(*) FROM fuel_entries"; do
  name=${check%%|*}
  sql=${check#*|}
  live=$(query "$LIVE" "$sql")
  restored=$(query "$SCRATCH" "$sql")
  if [ "$live" = "$restored" ]; then
    echo "OK        $name: $restored"
  else
    echo "MISMATCH  $name: live $live, restored $restored"
    status=1
  fi
done

if [ "$status" -eq 0 ]; then
  echo "Restore check passed."
else
  echo "Restore check FAILED (or data changed since the backup)." >&2
fi
exit "$status"
