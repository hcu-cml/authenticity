#!/usr/bin/env bash
# ef_all.sh [city ...] - execution-feedback track (harness/generate_ef.py), then scoring.
# Per city: start the graph (read-only), run the local models one after another and the
# API models in parallel to them, then score everything with the unchanged score_all.sh.
# Outputs: runs_ef/ (config: config_ef/). The single-call runs/ is only read.
source "$(dirname "$0")/common.sh"

export AUTHENTICITY_RUNS_DIR="${AUTHENTICITY_RUNS_DIR:-$KIT_DIR/runs_ef}"
export AUTHENTICITY_CONFIG_DIR="${AUTHENTICITY_CONFIG_DIR:-$KIT_DIR/config_ef}"
LOCAL="qwen2.5-coder-14b,qwen2.5-coder-32b,gpt-oss-20b,gpt-oss-120b,qwen3.8-27b"
API="claude-sonnet-5,claude-fable-5-1,claude-opus-5-5,gpt-6.1-sol,gpt-6-astra"
if [ "$#" -gt 0 ]; then cities=("$@"); else cities=("${CITIES[@]}"); fi
mkdir -p "$AUTHENTICITY_RUNS_DIR/_logs"

for city in "${cities[@]}"; do
  check_city "$city"
  log "=== EF generation: $city"
  bash "$KIT_DIR/scripts/04_start_city.sh" "$city"
  "$PY" "$KIT_DIR/harness/generate_ef.py" --models "$LOCAL" --city "$city" \
    > "$AUTHENTICITY_RUNS_DIR/_logs/ef_local_$city.log" 2>&1 & pl=$!
  "$PY" "$KIT_DIR/harness/generate_ef.py" --models "$API" --city "$city" \
    > "$AUTHENTICITY_RUNS_DIR/_logs/ef_api_$city.log" 2>&1 & pa=$!
  wait $pl || die "local EF generation failed for $city (see _logs/ef_local_$city.log)"
  wait $pa || die "API EF generation failed for $city (see _logs/ef_api_$city.log)"
  log "$city done"
done

log "=== unloading kit models before scoring"
for m in qwen2.5-coder:14b qwen2.5-coder:32b gpt-oss:20b gpt-oss:120b qwen3.8:27b; do ollama stop "$m" 2>/dev/null || true; done
ollama ps || true
bash "$KIT_DIR/scripts/score_all.sh" "${cities[@]}"
"$PY" "$KIT_DIR/harness/ef_summary.py"
