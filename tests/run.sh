#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
tmpdir=$(mktemp -d)
trap 'rm -f "$tmpdir/alerts_test"; rmdir "$tmpdir"' EXIT
cc -std=c11 -Wall -Wextra -Werror tests/alerts_test.c -o "$tmpdir/alerts_test"
"$tmpdir/alerts_test"
echo "Alert checks passed for controls, paired readings, stale audio, cooldown and retries."
