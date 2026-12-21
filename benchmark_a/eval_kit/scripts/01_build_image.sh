#!/usr/bin/env bash
# 01_build_image.sh - build the Neo4j 2025.10.1 image with the verified plugin JARs.
source "$(dirname "$0")/common.sh"

(cd "$KIT_DIR/neo4j/plugins" && sha256sum -c SHA256SUMS) || die "plugin JARs do not match SHA256SUMS"
log "building $IMAGE"
docker build -t "$IMAGE" "$KIT_DIR/neo4j"
docker run --rm --entrypoint "" "$IMAGE" neo4j --version
