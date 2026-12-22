#!/bin/sh
# Put a backup back:  deploy/restore.sh /backups/20261222-020000 /path/to/private-key.txt
# It replaces everything in the database and adds the photos. Practise it on another server.
set -eu
cd "$(dirname "$0")/.."
from=$(realpath "$1") key=$(realpath "$2")
(cd "$from" && sha256sum -c SHA256SUMS)
printf 'This replaces the whole database of this server. Type "replace" to go on: '
read -r answer
[ "$answer" = replace ]
docker compose stop nginx web worker beat reader
docker compose up -d --wait db
plain=$(mktemp)
trap 'rm -f "$plain"' EXIT
age -d -i "$key" -o "$plain" "$from/database.age"
docker compose exec -T db dropdb -U pd --if-exists --force pd
docker compose exec -T db createdb -U pd pd
docker compose exec -T db pg_restore -U pd -d pd --no-owner --exit-on-error <"$plain"
age -d -i "$key" "$from/photos.age" | docker compose run --rm -T --no-deps web tar -C /files -xf -
docker compose up -d
echo "Done. Now make a new backup and check that the console shows it."
