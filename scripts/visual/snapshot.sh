#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "$0")/../.." && pwd)"
commit="$(git -C "$root" rev-parse "${1:?commit required}^{commit}")"
output="${2:?output required}"
snapshot="$(mktemp -d "${TMPDIR:-/tmp}/atrio-snapshot.XXXXXX")"
trap 'rm -rf "$snapshot"' EXIT
git -C "$root" archive "$commit" | tar -x -C "$snapshot"
ln -s "$root/frontend/node_modules" "$snapshot/frontend/node_modules"
(cd "$snapshot/frontend" && npm run build)
ATRIO_VISUAL_COMMIT="$commit" ATRIO_VISUAL_SNAPSHOT="$snapshot" ATRIO_VISUAL_OUTPUT="$output" node "$root/scripts/visual/capture-snapshot.mjs"
