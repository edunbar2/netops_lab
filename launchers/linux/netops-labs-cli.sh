#!/usr/bin/env bash
set -euo pipefail

SOURCE="${BASH_SOURCE[0]:-$0}"
APP_DIR="$(cd -- "$(dirname -- "$SOURCE")/../.." && pwd -P)"
cd "$APP_DIR"

if [[ -x "$APP_DIR/.venv/bin/python" ]]; then
  PYTHON="$APP_DIR/.venv/bin/python"
elif command -v python3 >/dev/null 2>&1; then
  PYTHON="$(command -v python3)"
else
  echo "Python was not found. Install Python 3.10+ and run: python3 install/install.py"
  exit 1
fi

exec "$PYTHON" "$APP_DIR/gns3_ccnp_lab_generator.py" "$@"
