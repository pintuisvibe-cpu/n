#!/usr/bin/env bash
# Start the Guild Glory CDX web version.
# Usage:
#   ./run.sh              # standalone backend, port 8000
#   ./run.sh --port 9000  # custom port
#   ./run.sh --backend adb  # adb bridge mode (needs adb + connected device)
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec python3 "$DIR/app.py" "$@"
