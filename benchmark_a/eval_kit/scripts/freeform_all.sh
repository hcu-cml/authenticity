#!/usr/bin/env bash
# freeform_all.sh [generate|score|all] [city ...] - the free-form split (docs/FREEFORM.md).
# Same harness, prompt, model settings and scorer as the main run, restricted to
# --splits freeform. Outputs go to runs_freeform/ and the model list is config_ef/ (the ten
# models of the paper); runs/ and runs_ef/ are not touched.
source "$(dirname "$0")/common.sh"

export AUTHENTICITY_RUNS_DIR="${AUTHENTICITY_RUNS_DIR:-$KIT_DIR/runs_freeform}"
export AUTHENTICITY_CONFIG_DIR="${AUTHENTICITY_CONFIG_DIR:-$KIT_DIR/config_ef}"
LOCAL=(qwen2.5-coder-14b qwen2.5-coder-32b gpt-oss-20b gpt-oss-120b qwen3.8-27b)
API=(claude-sonnet-5 claude-fable-5-1 claude-opus-5-5 gpt-6.1-sol gpt-6-astra)

phase="${1:-all}"; [ "$#" -gt 0 ] && shift
case "$phase" in generate|score|all) ;; *) die "usage: freeform_all.sh [generate|score|all] [city ...]" ;; esac
[ -f "$KIT_DIR/data/questions/freeform.jsonl" ] \
  || die "data/questions/freeform.jsonl is missing: freeze the split first (docs/FREEFORM.md)"

# cities that have free-form questions; a city without any is skipped
mapfile -t have < <("$PY" - "$KIT_DIR" <<'EOF'
import sys
sys.path.insert(0, sys.argv[1] + "/harness")
import common as C
C.verify_manifest()
for c in C.CITIES:
    if C.questions(c, "freeform"):
        print(c)
EOF
)
have=("${have[@]%$'\r'}")
cities=()
if [ "$#" -gt 0 ]; then
  for c in "$@"; do check_city "$c"; cities+=("$c"); done
else
  for c in "${CITIES[@]}"; do
    case " ${have[*]} " in *" $c "*) cities+=("$c") ;; esac
  done
fi
[ "${#cities[@]}" -gt 0 ] || die "no city has free-form questions"
csv="$(IFS=,; echo "${cities[*]}")"
mkdir -p "$AUTHENTICITY_RUNS_DIR/_logs"
log "free-form split: cities ${cities[*]}; outputs in $AUTHENTICITY_RUNS_DIR"

if [ "$phase" != "score" ]; then
  if docker ps --format '{{.Names}}' | grep -qx "$CONTAINER"; then
    log "stopping Neo4j for the generation phase (it is not needed and frees RAM)"
    docker rm -f "$CONTAINER" >/dev/null
  fi
  failed=()
  for m in "${LOCAL[@]}" "${API[@]}"; do
    log "=== generating (free-form): $m"
    if ! "$PY" "$KIT_DIR/harness/generate.py" --model "$m" --cities "$csv" --splits freeform; then
      log "FAILED: $m (rerunning resumes where it stopped)"
      failed+=("$m")
    fi
  done
  log "free-form generation finished; failures: ${failed[*]:-none}"
  [ "${#failed[@]}" -eq 0 ] || die "generation incomplete: run this script again"
fi

if [ "$phase" != "generate" ]; then
  if command -v ollama >/dev/null && [ -n "$(ollama ps 2>/dev/null | tail -n +2)" ]; then
    log "NOTE: Ollama still has models loaded (ollama ps); stop them for clean execution timings"
  fi
  for city in "${cities[@]}"; do
    log "=== $city (free-form)"
    bash "$KIT_DIR/scripts/04_start_city.sh" "$city"
    "$PY" "$KIT_DIR/harness/verify_restore.py" --city "$city" || die "restore check failed for $city"
    "$PY" "$KIT_DIR/harness/gold_replay.py" --city "$city" --splits freeform \
      || die "gold replay failed for $city: the free-form gold does not reproduce; fix it before scoring"
    "$PY" "$KIT_DIR/harness/score.py" --city "$city" --splits freeform
  done
  "$PY" "$KIT_DIR/harness/audit_context.py" || log "WARNING: the context audit reported a problem (see above)"
  "$PY" "$KIT_DIR/harness/report_freeform.py"
fi
