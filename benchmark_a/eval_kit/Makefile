# Shortcuts for the Benchmark A rerun kit; every target calls a script you can also run directly.
#   make setup image dumps            once
#   make restore start verify CITY=helsinki
#   make smoke                        before any real run
#   make generate-all  then  make score-all
CITY  ?= helsinki
MODEL ?= qwen2.5-coder-14b
PY    ?= .venv/bin/python

.PHONY: setup env image dumps restore start verify smoke generate generate-all score score-all audit report stop

setup:        ; bash scripts/setup_python.sh
env:          ; bash scripts/00_check_env.sh
image:        ; bash scripts/01_build_image.sh
dumps:        ; bash scripts/02_download_dumps.sh
restore:      ; bash scripts/03_restore_city.sh $(CITY)
start:        ; bash scripts/04_start_city.sh $(CITY)
verify:       ; bash scripts/05_verify_city.sh $(CITY)
smoke:        ; $(PY) harness/smoke_test.py --model $(MODEL)
generate:     ; $(PY) harness/generate.py --model $(MODEL)
generate-all: ; bash scripts/generate_all.sh must all
score:        ; $(PY) harness/score.py --city $(CITY)
score-all:    ; bash scripts/score_all.sh
audit:        ; $(PY) harness/audit_context.py
report:       ; $(PY) harness/report.py
stop:         ; bash scripts/stop_neo4j.sh
