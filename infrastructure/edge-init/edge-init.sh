#!/bin/sh
# Creates, once, a local coursework CA and the edge's TLS certificate (SR-COMM-01), and prepares
# the access-log folder that the edge writes and the guard's Fail2ban reads (SR-AUTH-08).
# Self-signed on purpose (accepted for the coursework); the CA fingerprint is printed below.
set -eu

tls=/tls
nginx_uid=101

mkdir -p /var/log/edge
chown "$nginx_uid:$nginx_uid" /var/log/edge

if [ ! -s "$tls/edge.crt" ]; then
  cat > /tmp/ca.cnf <<'CNF'
[req]
distinguished_name = dn
x509_extensions = v3_ca
prompt = no
[dn]
CN = WhatsUp coursework local CA
[v3_ca]
basicConstraints = critical, CA:TRUE
keyUsage = critical, keyCertSign, cRLSign
subjectKeyIdentifier = hash
CNF
  cat > /tmp/edge.ext <<'EXT'
basicConstraints = critical, CA:FALSE
keyUsage = critical, digitalSignature
extendedKeyUsage = serverAuth
subjectAltName = DNS:localhost, DNS:edge, IP:127.0.0.1
subjectKeyIdentifier = hash
authorityKeyIdentifier = keyid, issuer
EXT
  openssl req -x509 -new -nodes -newkey ec -pkeyopt ec_paramgen_curve:P-256 -sha256 -days 825 \
    -config /tmp/ca.cnf -keyout "$tls/ca.key" -out "$tls/ca.crt"
  openssl req -new -nodes -newkey ec -pkeyopt ec_paramgen_curve:P-256 -subj "/CN=edge" \
    -keyout "$tls/edge.key" -out /tmp/edge.csr
  openssl x509 -req -in /tmp/edge.csr -CA "$tls/ca.crt" -CAkey "$tls/ca.key" -CAserial /tmp/ca.srl \
    -CAcreateserial -sha256 -days 397 -extfile /tmp/edge.ext -out "$tls/edge.crt"
  echo "edge-init: new coursework certificates created"
fi

chmod 600 "$tls/ca.key"
chown "$nginx_uid:$nginx_uid" "$tls/edge.key"
chmod 600 "$tls/edge.key"
chmod 644 "$tls/ca.crt" "$tls/edge.crt"
echo "edge-init: CA fingerprint $(openssl x509 -in "$tls/ca.crt" -noout -fingerprint -sha256)"
