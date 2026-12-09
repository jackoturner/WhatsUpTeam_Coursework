# Guard sidecar of the edge: Linux firewall (nftables) + Fail2ban.
# Runs inside the edge's network namespace (compose: network_mode "service:edge") with only the
# NET_ADMIN capability, so its rules protect the edge and nothing else (SR-CONF-07, SR-AUTH-08).
# Root inside the container is needed to change the firewall; every other capability is dropped.
FROM alpine:3.22

RUN apk add --no-cache fail2ban nftables \
    && rm -f /etc/fail2ban/jail.d/alpine-ssh.conf

COPY edge-firewall.nft /etc/nftables.d/edge-firewall.nft
COPY fail2ban.local /etc/fail2ban/fail2ban.local
COPY jail.d/whatsup.local /etc/fail2ban/jail.d/whatsup.local
COPY filter.d/whatsup-login.conf /etc/fail2ban/filter.d/whatsup-login.conf
COPY guard-start.sh /usr/local/bin/guard-start.sh

HEALTHCHECK --interval=10s --timeout=5s --start-period=20s --retries=5 \
    CMD fail2ban-client ping > /dev/null && nft list table inet whatsup_fw > /dev/null

ENTRYPOINT ["/bin/sh", "/usr/local/bin/guard-start.sh"]
