#!/usr/bin/env bash
# Runs the WhatsUp test layers in Docker (no Python or Node needed on the host).
# Usage, from anywhere (WSL or Git Bash):
#   bash test/run-tests.sh [smoke|acceptance|all|cyber|ethic]
#   cyber = the cyber profile (edge 80/443 + nftables firewall + Fail2ban + ClamAV)
#   ethic = the same stack, seen from outside by the Kali container (test/ethic_cyber_tests)
set -euo pipefail
# Git Bash on Windows would rewrite container paths such as /opt/… into C:/Program Files/Git/…
export MSYS_NO_PATHCONV=1

cd "$(dirname "$0")/.."

mode="${1:-all}"
marker="not cyber"
case "$mode" in
  smoke) target="smoke" ;;
  acceptance) target="acceptance" ;;
  all) target="smoke acceptance" ;;
  cyber) target="smoke acceptance monkey_tests"; marker="cyber" ;;
  ethic) target="" ;;
  *) echo "Usage: bash test/run-tests.sh [smoke|acceptance|all|cyber|ethic]" >&2; exit 2 ;;
esac

if [ ! -f .env ]; then
  cp .env.example .env
  echo "Created .env from .env.example."
fi

if [ "$mode" = cyber ] || [ "$mode" = ethic ]; then
  compose=(docker compose -f compose.yaml -f compose.cyber.yaml -f test/compose.test.yaml -f test/compose.cyber.test.yaml --profile test)
  echo "== Starting the cyber profile (edge 80/443, firewall, Fail2ban, ClamAV)…"
  echo "   The first start downloads the ClamAV virus database: allow several minutes."
  "${compose[@]}" up --build --detach --wait edge guard clamav backend frontend
  echo "== Loading the demo accounts (local development data only)…"
  "${compose[@]}" --profile devtools run --rm dev-seed
  if [ "$mode" = ethic ]; then
    echo "== Kali, from the outside network: firewall, TLS and headers of the edge…"
    mkdir -p test/reports/ethic
    "${compose[@]}" --profile kali run --rm --build kali bash /opt/ethic/check-edge.sh
    echo "   Stop the stack with: ${compose[*]/--profile test/} down"
    exit 0
  fi
  echo "== Collecting host-side evidence…"
  bash test/cyber-probe.sh
else
  compose=(docker compose -f compose.yaml -f test/compose.test.yaml --profile test)
  echo "== Starting the stack (database, backend, frontend :3000)…"
  "${compose[@]}" up --build --detach --wait frontend
fi

echo "== Running: pytest -m \"${marker}\" ${target}"
# shellcheck disable=SC2086  # word splitting of $target is intended
"${compose[@]}" run --rm --build tests python -m pytest -m "${marker}" ${target}

echo "== Done. JUnit report: test/reports/junit.xml"
echo "   Stop the stack with: ${compose[*]/--profile test/} down"
