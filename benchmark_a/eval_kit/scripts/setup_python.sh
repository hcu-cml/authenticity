#!/usr/bin/env bash
# setup_python.sh - create .venv with the kit's three Python dependencies.
set -euo pipefail
KIT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
python3 -m venv "$KIT_DIR/.venv"
"$KIT_DIR/.venv/bin/pip" install -q --upgrade pip
"$KIT_DIR/.venv/bin/pip" install -q -r "$KIT_DIR/requirements.txt"
"$KIT_DIR/.venv/bin/python" -c "import neo4j, openai, anthropic, sys; print('python', sys.version.split()[0], '| neo4j', neo4j.__version__, '| openai', openai.__version__, '| anthropic', anthropic.__version__)"
