#!/bin/sh
# Loads the edge firewall, then runs Fail2ban in the foreground.
set -eu

nft -f /etc/nftables.d/edge-firewall.nft
echo "guard: firewall loaded - inbound allowed: TCP 80 and 443 only"

# The edge creates its access log when nginx starts; Fail2ban follows that file.
while [ ! -f /var/log/edge/access.log ]; do
  echo "guard: waiting for /var/log/edge/access.log"
  sleep 2
done

exec fail2ban-server -f -x start
