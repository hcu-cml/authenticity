#!/usr/bin/env bash
# 05_verify_city.sh <city> - check the live graph: restore counts, Spatial layers, and a
# full gold replay (every gold answer must reproduce; also warms the page cache).
source "$(dirname "$0")/common.sh"

city="${1:-}"; [ -n "$city" ] || die "usage: $0 <city>"
check_city "$city"
"$PY" "$KIT_DIR/harness/verify_restore.py" --city "$city"
"$PY" "$KIT_DIR/harness/gold_replay.py" --city "$city"
