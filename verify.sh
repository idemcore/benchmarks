#!/usr/bin/env bash
# Offline verification for the Idemcore Level-B benchmark dataset.
# No network access and no third-party dependencies.
set -euo pipefail
cd "$(dirname "$0")"

if command -v sha256sum >/dev/null 2>&1; then
  sha256sum -c SHA256SUMS.txt
elif command -v shasum >/dev/null 2>&1; then
  shasum -a 256 -c SHA256SUMS.txt
else
  echo "sha256sum/shasum not found; SHA256SUMS.txt is checked by verify_benchmarks.py"
fi

exec python3 verify_benchmarks.py
