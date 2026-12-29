# One-shot init of the edge: coursework TLS certificates and the shared log folder.
# Root inside this short-lived container is needed to hand the files to the nginx user (uid 101).
FROM alpine:3.22

RUN apk add --no-cache openssl
COPY edge-init.sh /usr/local/bin/edge-init.sh

ENTRYPOINT ["/bin/sh", "/usr/local/bin/edge-init.sh"]
