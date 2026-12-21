#!/usr/bin/env bash
# Shared settings for the kit's scripts. Override any value in the environment or in .env.
set -euo pipefail

KIT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if [ -f "$KIT_DIR/.env" ]; then set -a; . "$KIT_DIR/.env"; set +a; fi

IMAGE="${IMAGE:-authenticity/neo4j:2025.10.1-kit}"
CONTAINER="${CONTAINER:-authenticity-neo4j}"
DUMPS_DIR="${DUMPS_DIR:-$KIT_DIR/dumps}"
NEO4J_PASSWORD="${NEO4J_PASSWORD:-neo4jneo4j}"
BOLT_PORT="${BOLT_PORT:-7687}"
HTTP_PORT="${HTTP_PORT:-7474}"
PY="${PY:-$KIT_DIR/.venv/bin/python}"
[ -x "$PY" ] || PY="$(command -v python3)"
CITIES=(helsinki zurich hamburg nyc tokyo)          # smallest store first

# read a value from config/run.json, e.g.: cfg neo4j heap
cfg() {
  "$PY" -c 'import functools, json, sys
v = functools.reduce(lambda d, k: d[k], sys.argv[2:], json.load(open(sys.argv[1])))
print(str(v).lower() if isinstance(v, bool) else v)' "$KIT_DIR/config/run.json" "$@" | tr -d '\r'
}
HEAP="${HEAP:-$(cfg neo4j heap)}"
PAGECACHE="${PAGECACHE:-$(cfg neo4j pagecache)}"
READ_ONLY="${READ_ONLY:-$(cfg neo4j read_only)}"

export NEO4J_URI="${NEO4J_URI:-bolt://127.0.0.1:$BOLT_PORT}"
export NEO4J_USER="${NEO4J_USER:-neo4j}"
export NEO4J_PASSWORD

log() { printf '[%s] %s\n' "$(date +%H:%M:%S)" "$*"; }
die() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }
check_city() {
  case " ${CITIES[*]} " in *" $1 "*) ;; *) die "unknown city '$1' (one of: ${CITIES[*]})" ;; esac
}
volume() { echo "authenticity_$1"; }
dump_file() { echo "$DUMPS_DIR/authenticity_$1_v1_0.dump"; }
