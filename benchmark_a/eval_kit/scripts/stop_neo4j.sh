#!/usr/bin/env bash
# stop_neo4j.sh - stop and remove the kit's Neo4j container (volumes are kept).
source "$(dirname "$0")/common.sh"
docker rm -f "$CONTAINER" >/dev/null 2>&1 && log "stopped $CONTAINER" || log "$CONTAINER was not running"
