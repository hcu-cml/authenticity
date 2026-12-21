#!/usr/bin/env bash
# 03_restore_city.sh <city> [--force] - load a city's dump into its own Docker volume
# (authenticity_<city>). Once restored, switching cities is a restart, not a reload.
# Refuses to overwrite an already restored volume unless --force is given.
source "$(dirname "$0")/common.sh"

city="${1:-}"; [ -n "$city" ] || die "usage: $0 <city> [--force]"
check_city "$city"
dump="$(dump_file "$city")"
[ -f "$dump" ] || die "missing $dump (run scripts/02_download_dumps.sh $city)"
vol="$(volume "$city")"

docker volume create "$vol" >/dev/null
has_db="$(docker run --rm --entrypoint "" -v "$vol:/data" "$IMAGE" sh -c 'ls /data/databases/neo4j 2>/dev/null | head -1' || true)"
if [ -n "$has_db" ] && [ "${2:-}" != "--force" ]; then
  log "$vol already holds a database; nothing to do (use --force to reload)"
  exit 0
fi
if docker ps --format '{{.Names}}' | grep -qx "$CONTAINER"; then
  log "stopping $CONTAINER so the volume is not in use"
  docker rm -f "$CONTAINER" >/dev/null
fi

log "restoring $city from $(basename "$dump") into volume $vol"
t0=$(date +%s)
docker run --rm --entrypoint "" \
  -v "$vol:/data" -v "$dump:/backups/neo4j.dump:ro" \
  "$IMAGE" neo4j-admin database load neo4j --from-path=/backups --overwrite-destination=true
dt=$(( $(date +%s) - t0 ))
mkdir -p "$KIT_DIR/runs/_env"
printf '%s\t%s\t%s\t%ss\n' "$(date -Is)" "$city" "$(basename "$dump")" "$dt" >> "$KIT_DIR/runs/_env/restores.tsv"
log "restored $city in ${dt}s; next: scripts/04_start_city.sh $city"
