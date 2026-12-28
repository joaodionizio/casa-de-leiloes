#!/usr/bin/env bash
# Export a private PostgreSQL snapshot to the ignored local backups/ folder.
# This script reads production data, but never modifies it or runs a restore.
set -Eeuo pipefail
umask 077

if [[ -z "${BACKUP_DATABASE_URL:-}" ]]; then
  echo "Configure BACKUP_DATABASE_URL with the direct PostgreSQL connection URL." >&2
  exit 2
fi
if [[ ! "${BACKUP_DATABASE_URL}" =~ ^postgres(ql)?:// ]]; then
  echo "BACKUP_DATABASE_URL must be a PostgreSQL URL." >&2
  exit 2
fi
for tool in python3 pg_dump pg_restore shasum; do
  if ! command -v "$tool" >/dev/null 2>&1; then
    echo "Missing local command: $tool" >&2
    exit 2
  fi
done

# libpq gives URI options precedence over PGSSLMODE. Require an explicit
# encrypted mode and reject alternative settings that could override it.
if ! python3 - <<'PY'
import os
import sys
from urllib.parse import parse_qsl, urlsplit

try:
    url = urlsplit(os.environ["BACKUP_DATABASE_URL"])
    query = parse_qsl(url.query, keep_blank_values=True)
    modes = [value for key, value in query if key == "sslmode"]
    alternatives = any(key in {"ssl", "requiressl", "service", "servicefile",
                               "host", "hostaddr"}
                       or (key == "gssencmode" and value != "disable")
                       for key, value in query)
    valid = (url.hostname and "%" not in url.hostname
             and len(modes) == 1
             and modes[0] in {"require", "verify-ca", "verify-full"})
    sys.exit(0 if valid and not alternatives else 1)
except (ValueError, KeyError):
    sys.exit(1)
PY
then
  echo "BACKUP_DATABASE_URL must specify one sslmode=require, verify-ca or verify-full." >&2
  exit 2
fi

root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
destination="$root/backups"
mkdir -p -- "$destination"
timestamp="$(date -u +'%Y%m%dT%H%M%SZ')"
# BSD mktemp on macOS requires the Xs at the end of the template.
temp="$(mktemp "$destination/.pending-XXXXXXXX")"
nonce="${temp##*/}"
nonce="${nonce#.pending-}"
archive="$destination/atrio-postgres-$timestamp-$nonce.dump"
manifest="${archive%.dump}.manifest.txt"
checksum="$archive.sha256"
completed=0
cleanup() {
  if [[ "$completed" != 1 ]]; then
    rm -f "$temp" "$archive" "$manifest" "$checksum"
  fi
}
trap cleanup EXIT

# SSL is required for external access. No URI or credential is printed.
PGSSLMODE=require PGGSSENCMODE=disable pg_dump \
  --dbname="$BACKUP_DATABASE_URL" \
  --format=custom \
  --no-owner \
  --no-acl \
  --file="$temp"

# A readable table-of-contents is a quick validity check, not a test restore.
pg_restore --list "$temp" > "$manifest"
if [[ ! -s "$temp" || ! -s "$manifest" ]]; then
  echo "The archive or its manifest is empty." >&2
  exit 1
fi
mv "$temp" "$archive"
shasum -a 256 "$archive" > "$checksum"
completed=1

printf 'Exported: %s\n' "$archive"
printf 'Manifest: %s\n' "$manifest"
printf 'SHA-256:  %s\n' "$checksum"
printf '%s\n' 'Next step: restore into an isolated, disposable PostgreSQL instance.'
