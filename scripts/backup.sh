#!/bin/sh
# TankIQ database backup: runs in the "backup" service of docker-compose.yml.
#
#   sh /scripts/backup.sh          back up now, then once a day (the service)
#   sh /scripts/backup.sh --once   back up once and exit:
#                                  docker compose exec backup sh /scripts/backup.sh --once
#
# Writes /backups/tankiq-<UTC time>.dump (pg_dump's compressed custom format;
# restore with pg_restore, see scripts/restore-check.sh) and deletes backups
# older than BACKUP_KEEP_DAYS (default 7). Deleting an account therefore
# removes its data from the backups within that many days, as the privacy page
# promises. Connection settings come from the PG* environment variables.
set -eu

KEEP_DAYS="${BACKUP_KEEP_DAYS:-7}"
# Backups contain personal data: readable by their owner only
umask 077

back_up() {
  file="/backups/tankiq-$(date -u +%Y%m%d-%H%M%S).dump"
  # Write under a temporary name, so a failed run never leaves a broken backup
  if pg_dump --format=custom --file="$file.partial"; then
    mv "$file.partial" "$file"
    echo "Backup written: $file ($(du -h "$file" | cut -f1))"
  else
    rm -f "$file.partial"
    echo "Backup FAILED" >&2
    return 1
  fi
  find /backups -name 'tankiq-*.dump' -mmin +$((KEEP_DAYS * 24 * 60)) -print -delete \
    | sed 's/^/Deleted old backup: /'
}

if [ "${1:-}" = "--once" ]; then
  back_up
  exit
fi

while true; do
  back_up || true  # try again tomorrow; the failure is in the log
  sleep 86400
done
