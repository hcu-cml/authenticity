#!/usr/bin/env bash
# 04_start_city.sh <city> - start Neo4j on a restored city volume (read-only, ports on
# 127.0.0.1 only) and wait until it answers. Stops any running kit container first.
source "$(dirname "$0")/common.sh"

city="${1:-}"; [ -n "$city" ] || die "usage: $0 <city>"
check_city "$city"
vol="$(volume "$city")"
docker volume inspect "$vol" >/dev/null 2>&1 || die "volume $vol not found (run scripts/03_restore_city.sh $city)"

docker rm -f "$CONTAINER" >/dev/null 2>&1 || true
log "starting $city: heap $HEAP, pagecache $PAGECACHE, read_only $READ_ONLY, bolt 127.0.0.1:$BOLT_PORT"
docker run -d --name "$CONTAINER" \
  -p "127.0.0.1:$HTTP_PORT:7474" -p "127.0.0.1:$BOLT_PORT:7687" \
  -v "$vol:/data" -v "authenticity_logs_$city:/logs" \
  -e NEO4J_AUTH="neo4j/$NEO4J_PASSWORD" \
  -e NEO4J_server_memory_heap_initial__size="$HEAP" \
  -e NEO4J_server_memory_heap_max__size="$HEAP" \
  -e NEO4J_server_memory_pagecache_size="$PAGECACHE" \
  -e NEO4J_server_databases_default__to__read__only="$READ_ONLY" \
  "$IMAGE" >/dev/null

for _ in $(seq 1 120); do
  live="$("$PY" -c '
from neo4j import GraphDatabase
import os
d = GraphDatabase.driver(os.environ["NEO4J_URI"], auth=(os.environ["NEO4J_USER"], os.environ["NEO4J_PASSWORD"]))
with d.session(database="neo4j") as s:
    print(s.run("MATCH (x:Dataset) RETURN x.name AS n").single()["n"])
d.close()' 2>/dev/null || true)"
  if [ -n "$live" ]; then
    log "Neo4j is up; live dataset: $live"
    exit 0
  fi
  sleep 5
done
docker logs --tail 50 "$CONTAINER"
die "Neo4j did not come up within 10 minutes (see the log above)"
