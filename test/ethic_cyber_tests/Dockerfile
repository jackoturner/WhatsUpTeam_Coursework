# Kali Linux tool box for the ethical-hacking checks run from OUTSIDE the application.
# It joins only the "outside" network, so the one host it can reach in the stack is the edge.
# Kali publishes no version tags: the image is pinned by digest (SR-CONF-04, CR-16).
FROM kalilinux/kali-rolling@sha256:84f3e2652478d27ec240743a5935be6948c409e099207f407517f7891ab56321

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl nmap openssl sslscan \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home tester

COPY check-edge.sh /opt/ethic/check-edge.sh
USER tester
WORKDIR /evidence
CMD ["bash"]
