#!/usr/bin/env bash
# 00_check_env.sh - record the machine's environment (run before the first run and
# after any hardware, driver or software change) and warn about memory and disk.
source "$(dirname "$0")/common.sh"

out="$KIT_DIR/runs/_env/env_$(date +%Y%m%d_%H%M%S).txt"
mkdir -p "$(dirname "$out")"
{
  echo "date:  $(date -Is)"
  echo "host:  $(hostname)"
  uname -a
  echo "--- cpu";    lscpu 2>/dev/null | grep -E 'Model name|^CPU\(s\)|Thread|Socket' || true
  echo "--- memory"; free -g
  echo "--- disk";   df -h "$KIT_DIR" 2>/dev/null; [ -d "$DUMPS_DIR" ] && df -h "$DUMPS_DIR"
  docker info --format 'docker root: {{.DockerRootDir}}  docker memory: {{.MemTotal}}  cpus: {{.NCPU}}' 2>/dev/null || echo "docker: not reachable"
  echo "--- gpu";    nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader 2>/dev/null || echo "nvidia-smi: not found"
  echo "--- software"
  docker --version 2>/dev/null || echo "docker: not found"
  "$PY" --version
  ollama --version 2>/dev/null || echo "ollama: not found"
  for m in neo4j openai anthropic; do
    "$PY" -c "import $m; print('$m', $m.__version__)" 2>/dev/null || echo "$m: not installed"
  done
  echo "--- neo4j settings"
  echo "image $IMAGE  heap $HEAP  pagecache $PAGECACHE  read_only $READ_ONLY  bolt 127.0.0.1:$BOLT_PORT"
  echo "--- plugin jars"
  (cd "$KIT_DIR/neo4j/plugins" && sha256sum -c SHA256SUMS)
  echo "--- data manifest"
  (cd "$KIT_DIR/data" && sha256sum -c --quiet MANIFEST.sha256 && echo "data/: all files match MANIFEST.sha256")
} 2>&1 | tee "$out"

mem_gib=$(free -g | awk '/^Mem:/{print $2}')
need=$(( ${HEAP%g} + ${PAGECACHE%g} ))
if [ "$need" -gt $(( mem_gib * 80 / 100 )) ]; then
  echo "WARNING: heap + pagecache = ${need} GiB exceeds 80 % of ${mem_gib} GiB RAM; lower them in config/run.json"
fi
free_gib=$(df -BG --output=avail "$(docker info --format '{{.DockerRootDir}}' 2>/dev/null || echo /)" 2>/dev/null | tail -1 | tr -dc 0-9)
if [ -n "$free_gib" ] && [ "$free_gib" -lt 200 ]; then
  echo "NOTE: ${free_gib} GiB free under Docker's root; all five restored cities need about 190 GiB"
  echo "      (Tokyo alone about 115 GiB). Restore and delete cities one at a time if short."
fi
echo "written: $out"
