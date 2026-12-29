#!/usr/bin/env bash
# Outside view of the edge: EH-01 surface map and EH-13 TLS/headers audit.
# Read-only checks of our OWN local stack; the target is fixed to the edge container.
# Rules of engagement: test/README.md, section "Rules of engagement".
# Evidence: one folder per run under test/reports/ethic/<timestamp>/ (mounted at /evidence).
set -euo pipefail

target=edge
ca=/tls/ca.crt
run_dir="/evidence/$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$run_dir"
cd "$run_dir"
echo "== Evidence folder: test/reports/ethic/$(basename "$run_dir")"

{
  echo "date_utc: $(date -u +%FT%TZ)"
  echo "target: $target ($(getent hosts "$target" | awk '{print $1}'))"
  echo "tester_container_address: $(hostname -i)"
} | tee scope.txt

echo "== EH-01 / CY-01: which TCP ports answer from outside? (expected: 80 and 443 open, the rest filtered)"
nmap -sT -Pn -p- --min-rate 2000 -T4 -oN nmap-all-ports.txt "$target" > /dev/null
grep -E "^[0-9]+/tcp|Not shown|filtered" nmap-all-ports.txt | tee nmap-summary.txt

echo "== EH-01: service banners on 80 and 443 (expected: Server header HAL9000, no nginx version)"
nmap -sT -Pn -sV -p 80,443 -oN nmap-services.txt "$target" > /dev/null
grep -E "^[0-9]+/tcp" nmap-services.txt

echo "== EH-13 / SR-COMM-02: TLS protocols and ciphers (expected: TLSv1.2 and TLSv1.3 enabled only)"
sslscan --no-colour "$target:443" > sslscan.txt
grep -E "^(SSLv|TLSv)" sslscan.txt

echo "== EH-13 / SR-COMM-03: HTTP redirect and security headers"
curl -sS -o /dev/null -D http-redirect.txt "http://$target/"
curl -sS -o /dev/null -D https-headers.txt --cacert "$ca" "https://$target/"
grep -iE "^(HTTP/|location:)" http-redirect.txt
grep -iE "^(HTTP/|server:|strict-transport-security|content-security-policy|x-frame-options|x-content-type-options|referrer-policy)" https-headers.txt

echo "== EH-13: certificate presented by the edge"
openssl s_client -connect "$target:443" -servername "$target" -CAfile "$ca" < /dev/null 2> /dev/null \
  | openssl x509 -noout -subject -issuer -dates -ext subjectAltName | tee certificate.txt

echo "== Done. Compare with the expected results in test/README.md (Kali section) and keep the folder as evidence."
