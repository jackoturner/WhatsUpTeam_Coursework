#!/usr/bin/env bash
# Collects host-side evidence for the cyber tests into test/reports/cyber/.
# The pytest runner cannot see the host or other containers' insides, so this script records:
#   compose-config.json        resolved deployment configuration (CY-01 AC1)
#   ps.jsonl                   running services and health (smoke)
#   nft-ruleset.txt            the live firewall in the edge (CY-01 AC2)
#   edge-internal-health.txt   the health port answers INSIDE the edge (CY-01 AC3)
#   f2b-status.txt / f2b-settings.txt / f2b-regex.txt   Fail2ban jail and filter (CY-03 AC1/AC2)
#   ban-check.json             ban -> probe-a blocked, probe-b fine -> unban (CY-03 AC3/AC4)
# Called by: bash test/run-tests.sh cyber   (the cyber stack must already be up)
set -euo pipefail
# Git Bash on Windows would rewrite container paths such as /opt/… into C:/Program Files/Git/…
export MSYS_NO_PATHCONV=1

cd "$(dirname "$0")/.."
out=test/reports/cyber
mkdir -p "$out"

deploy=(docker compose -f compose.yaml -f compose.cyber.yaml)
compose=(docker compose -f compose.yaml -f compose.cyber.yaml -f test/compose.test.yaml -f test/compose.cyber.test.yaml)
guard=("${compose[@]}" exec -T guard)
banned_address=10.231.0.50

"${deploy[@]}" config --format json > "$out/compose-config.json"
"${compose[@]}" ps --format json > "$out/ps.jsonl"
"${guard[@]}" nft list ruleset > "$out/nft-ruleset.txt"
"${compose[@]}" exec -T edge wget -qO- http://127.0.0.1:8081/healthz > "$out/edge-internal-health.txt"
"${guard[@]}" fail2ban-client status whatsup-login > "$out/f2b-status.txt"
for key in maxretry findtime bantime; do
  "${guard[@]}" fail2ban-client get whatsup-login "$key"
done > "$out/f2b-settings.txt"
tr -d '\r' < test/cyber/f2b-sample-access.txt \
  | "${guard[@]}" sh -c 'cat > /tmp/f2b-sample.log && fail2ban-regex /tmp/f2b-sample.log /etc/fail2ban/filter.d/whatsup-login.conf' \
  > "$out/f2b-regex.txt"

# One HTTPS request from a probe container; prints the HTTP status, 000 when no connection opens.
probe() { "${compose[@]}" --profile probe run --rm --no-deps "$1" 2>/dev/null || true; }

before_ban=$(probe probe-a)
"${guard[@]}" fail2ban-client set whatsup-login banip "$banned_address" > /dev/null
banned=$(probe probe-a)
other_while_banned=$(probe probe-b)
ban_list=$("${guard[@]}" fail2ban-client get whatsup-login banned | tr -d '\r\n"')
"${guard[@]}" fail2ban-client set whatsup-login unbanip "$banned_address" > /dev/null
after_unban=$(probe probe-a)

printf '{"banned_address": "%s", "before_ban": "%s", "banned": "%s", "other_while_banned": "%s", "after_unban": "%s", "ban_list": "%s"}\n' \
  "$banned_address" "$before_ban" "$banned" "$other_while_banned" "$after_unban" "$ban_list" > "$out/ban-check.json"

echo "== Cyber evidence written to $out/"
