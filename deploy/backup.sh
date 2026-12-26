#!/bin/sh
# Daily encrypted backup of the database and the photos. Run it on the server, from the project folder.
#   BACKUP_RECIPIENT  the public key made by age-keygen. The private key must NOT be on this server.
#   BACKUP_DIR        where to put the files; copy them to a second place too
#   BACKUP_DAYS       how long to keep them (default 30)
set -eu
cd "$(dirname "$0")/.."
: "${BACKUP_RECIPIENT:?}" "${BACKUP_DIR:?}"
stamp=$(date +%Y%m%d-%H%M%S)
part="$BACKUP_DIR/$stamp.part"

report() { docker compose exec -T web python manage.py report_backup "$@" || true; }
trap 'status=$?; rm -rf "$part"; [ $status -eq 0 ] || report failed "The backup script stopped with an error."' EXIT

umask 077
mkdir -p "$part"
# The database first: a photo that arrives meanwhile is then extra, never missing.
# Each half is checked by itself, because a pipe hides a failure of its first command.
docker compose exec -T db sh -c 'pg_dump -U pd -Fc pd && echo ok >&2' 2>"$part/status" | age -r "$BACKUP_RECIPIENT" -o "$part/database.age"
grep -qx ok "$part/status"
docker compose exec -T web sh -c 'tar -C /files -cf - . && echo ok >&2' 2>"$part/status" | age -r "$BACKUP_RECIPIENT" -o "$part/photos.age"
grep -qx ok "$part/status"
rm "$part/status"
(cd "$part" && sha256sum ./*.age >SHA256SUMS)
mv "$part" "$BACKUP_DIR/$stamp"
find "$BACKUP_DIR" -mindepth 1 -maxdepth 1 -type d -name '20*' -mtime "+${BACKUP_DAYS:-30}" -exec rm -rf {} +
report done "Backup $stamp finished."
