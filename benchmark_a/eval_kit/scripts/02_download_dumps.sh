#!/usr/bin/env bash
# 02_download_dumps.sh [city ...] - download the AuthentiCity dumps from Zenodo
# (record 21547211) into $DUMPS_DIR and verify each against Zenodo's MD5.
# Resumes partial downloads. About 27 GiB for all five cities.
source "$(dirname "$0")/common.sh"

RECORD=21547211
if [ "$#" -gt 0 ]; then cities=("$@"); else cities=("${CITIES[@]}"); fi
mkdir -p "$DUMPS_DIR"
meta="$(curl -fsSL "https://zenodo.org/api/records/$RECORD")" || die "cannot reach the Zenodo API"

for city in "${cities[@]}"; do
  check_city "$city"
  key="authenticity_${city}_v1_0.dump"
  read -r url md5 size < <(printf '%s' "$meta" | "$PY" -c '
import json, sys
f = next((f for f in json.load(sys.stdin)["files"] if f["key"] == sys.argv[1]), None)
if f is None:
    sys.exit("file %s not in the Zenodo record" % sys.argv[1])
print(f["links"]["self"], f["checksum"].split(":", 1)[1], f["size"])' "$key" | tr -d '\r')
  dest="$DUMPS_DIR/$key"
  if [ -f "$dest" ] && [ "$(md5sum "$dest" | cut -d' ' -f1)" = "$md5" ]; then
    log "$key already present and verified"
    continue
  fi
  log "downloading $key ($(( size / 1024 / 1024 )) MiB)"
  curl -fL --retry 5 --retry-delay 10 -C - -o "$dest.part" "$url"
  got="$(md5sum "$dest.part" | cut -d' ' -f1)"
  [ "$got" = "$md5" ] || die "$key: MD5 $got does not match Zenodo's $md5 (delete $dest.part and retry)"
  mv "$dest.part" "$dest"
  log "$key verified (md5 $md5)"
done
