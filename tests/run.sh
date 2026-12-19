#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
tmpdir=$(mktemp -d)
trap 'rm -f "$tmpdir/alerts_test" "$tmpdir/replay"; rmdir "$tmpdir"' EXIT
cc -std=c11 -Wall -Wextra -Werror tests/alerts_test.c -o "$tmpdir/alerts_test"
"$tmpdir/alerts_test"
cc -std=c11 -Wall -Wextra -Werror tests/accuracy/replay_log.c -o "$tmpdir/replay"
result=$("$tmpdir/replay" <<'LOG'
I (1000) LAB6: RMS 45 | support |
W (1300) LAB6: Microphone read interrupted (ESP_ERR_TIMEOUT, 0 bytes)
I (2000) LAB6: RMS 52 | matched pair |
I (3000) LAB6: RMS 57 | matched pair |
LOG
)
echo "$result" | grep -q '^Would submit at window 4$'
echo "$result" | grep -q '1 simulated submissions$'
echo "Alert checks passed for controls, paired readings, stale audio, cooldown and retries."
