#!/usr/bin/env bash
# Rebuild the "Algo Pass Off" share package locally. Read-only on all DBs; no network; no Drive calls.
set -euo pipefail
cd "$(dirname "$0")/../.."
exec nice -n 10 python3 research/ops/share_package.py "$@"
