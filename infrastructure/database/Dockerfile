FROM mysql:8.4

# Install system security fixes without changing the MySQL version. MySQL Shell and
# gosu have known vulnerabilities and are not needed: the server runs as mysql.
RUN microdnf update -y --disablerepo='mysql*' \
    && microdnf remove -y mysql-shell \
    && microdnf clean all \
    && rm -f /usr/local/bin/gosu

COPY init/ /docker-entrypoint-initdb.d/

USER mysql
