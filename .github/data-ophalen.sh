#!/usr/bin/env bash
# Zet de laatste versie van branch `data` in de map `dataset`.
# Stapuitvoer `basis` is de commit waar die uit komt, of leeg als de branch nog niet bestaat.
set -euo pipefail

mkdir dataset
code=0
git ls-remote --exit-code origin refs/heads/data > /dev/null || code=$?
if [ "$code" -eq 2 ]; then
  echo "Branch data bestaat nog niet."
  exit 0
fi
# Elke andere fout stopt de run. Met een lege dataset verdergaan zou de historie vervangen.
[ "$code" -eq 0 ] || exit "$code"
git fetch --quiet --depth 1 origin refs/heads/data
git archive FETCH_HEAD | tar -x -C dataset
echo "basis=$(git rev-parse FETCH_HEAD)" >> "$GITHUB_OUTPUT"
