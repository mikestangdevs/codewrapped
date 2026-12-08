#!/bin/sh
# codewrapped: spotify wrapped for your coding agents. https://codewrapped.ai
#
#   curl -fsSL https://codewrapped.ai/install.sh | sh
#   curl -fsSL https://codewrapped.ai/install.sh | sh -s -- --year 2025
#
# installs nothing permanent: uses uvx or pipx if you have them, otherwise runs the
# source from github with your own python 3.9+, from a temp folder it deletes after.
set -eu

if command -v uvx >/dev/null 2>&1; then exec uvx codewrapped-cli "$@"; fi
if command -v pipx >/dev/null 2>&1; then exec pipx run codewrapped-cli "$@"; fi

PY=""
for p in python3 python; do
  if command -v "$p" >/dev/null 2>&1 && "$p" -c 'import sys; sys.exit(sys.version_info < (3, 9))' 2>/dev/null; then PY=$p; break; fi
done
if [ -z "$PY" ]; then
  echo "codewrapped needs python 3.9+, or uv (https://docs.astral.sh/uv/)" >&2
  exit 1
fi

TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
curl -fsSL https://github.com/mikestangdevs/codewrapped/archive/refs/heads/main.tar.gz | tar -xz -C "$TMP"
PYTHONPATH="$TMP/codewrapped-main" "$PY" -m codewrapped "$@"
