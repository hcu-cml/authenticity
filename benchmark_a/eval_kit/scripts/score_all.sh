#!/usr/bin/env bash
# score_all.sh [city ...] - phase 2: for each city, start its graph, verify the restore,
# replay every gold query (must reproduce; also warms the page cache), then score every
# model's answers in config order. Finishes with the context audit and the report.
#
# Keep the LLM server idle during this phase (e.g. `sudo systemctl stop ollama`), so the
# execution timings are free of GPU/CPU load from model serving.
source "$(dirname "$0")/common.sh"

if [ "$#" -gt 0 ]; then cities=("$@"); else cities=("${CITIES[@]}"); fi
if command -v ollama >/dev/null && [ -n "$(ollama ps 2>/dev/null | tail -n +2)" ]; then
  log "NOTE: Ollama still has models loaded (ollama ps); stop them for clean execution timings"
fi

for city in "${cities[@]}"; do
  check_city "$city"
  log "=== $city"
  bash "$KIT_DIR/scripts/04_start_city.sh" "$city"
  "$PY" "$KIT_DIR/harness/verify_restore.py" --city "$city" || die "restore check failed for $city"
  "$PY" "$KIT_DIR/harness/gold_replay.py" --city "$city" \
    || die "gold replay failed for $city: no score from this instance is valid; see README, 'If the gold replay fails'"
  "$PY" "$KIT_DIR/harness/score.py" --city "$city"
done

"$PY" "$KIT_DIR/harness/audit_context.py" || log "WARNING: the context audit reported a problem (see above)"
"$PY" "$KIT_DIR/harness/report.py"
