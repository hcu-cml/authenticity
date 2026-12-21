#!/usr/bin/env bash
# generate_all.sh [must|optional|all] [local|api|all] - phase 1: generate answers for every
# enabled model of config/models.json, one model after another.
#
# Generation needs no database, so local models run with Neo4j stopped: the RAM goes to
# model loading and the timings are free of database load. API models can run at the same
# time in a second terminal:   scripts/generate_all.sh must local
#                              scripts/generate_all.sh must api
source "$(dirname "$0")/common.sh"

priority="${1:-must}"; kind="${2:-all}"
mapfile -t models < <("$PY" - "$KIT_DIR/config/models.json" "$priority" "$kind" <<'EOF'
import json, sys
for m in json.load(open(sys.argv[1]))["models"]:
    local = m["backend"] in ("ollama", "openai_compatible")
    if not m.get("enabled", True):
        continue
    if sys.argv[2] != "all" and m.get("priority") != sys.argv[2]:
        continue
    if (sys.argv[3] == "local" and not local) or (sys.argv[3] == "api" and local):
        continue
    print(m["name"])
EOF
)
models=("${models[@]%$'\r'}")
[ "${#models[@]}" -gt 0 ] || die "no enabled models match priority=$priority kind=$kind"

if [ "$kind" != "api" ] && docker ps --format '{{.Names}}' | grep -qx "$CONTAINER"; then
  log "stopping Neo4j for the generation phase (it is not needed and frees RAM)"
  docker rm -f "$CONTAINER" >/dev/null
fi

failed=()
for m in "${models[@]}"; do
  log "=== generating: $m"
  if ! "$PY" "$KIT_DIR/harness/generate.py" --model "$m"; then
    log "FAILED: $m (see the output above; rerunning resumes where it stopped)"
    failed+=("$m")
  fi
done
log "generation finished for ${#models[@]} models; failures: ${failed[*]:-none}"
[ "${#failed[@]}" -eq 0 ]
