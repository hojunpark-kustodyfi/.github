#!/usr/bin/env bash
# Deprecated compatibility launcher. The report implementation lives in daily_report.py.

set -euo pipefail

PYTHON_BIN="${PYTHON_BIN:-python3}"
SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" 2>/dev/null && pwd || true)

if [ -n "$SCRIPT_DIR" ] && [ -f "$SCRIPT_DIR/daily_report.py" ]; then
  exec "$PYTHON_BIN" "$SCRIPT_DIR/daily_report.py" "$@"
fi

# Keep existing `curl .../daily_report.sh | bash` callers working during migration.
curl -fsSL \
  https://raw.githubusercontent.com/KustodyFi/.github/main/scripts/daily_report.py \
  | "$PYTHON_BIN" - "$@"
