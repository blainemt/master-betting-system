#!/usr/bin/env bash
# Commit ONLY the given paths using a private index (shared .git/index lags other lanes). Retries on HEAD races. Never pushes.
# usage: gitcommit.sh "message" path...
cd /workspace/master-betting || exit 1
msg="$1"; shift; export GIT_INDEX_FILE=/tmp/offfeed.index
for i in 1 2 3 4 5 6; do
  git read-tree HEAD && git add -- "$@" && git commit -q -m "$msg" && { git log --oneline -1; exit 0; }
  sleep 15
done; exit 1
