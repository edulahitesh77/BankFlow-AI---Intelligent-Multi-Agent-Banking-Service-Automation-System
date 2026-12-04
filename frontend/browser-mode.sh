#!/bin/sh
set -eu
case "${BANKFLOW_BROWSER_MODE:-http}" in
    http) echo 'listen 443;' ;;
    https) cat <<'TLS'
listen 443 ssl;
ssl_certificate /tls/cert.pem;
ssl_certificate_key /tls/key.pem;
ssl_protocols TLSv1.2 TLSv1.3;
TLS
        ;;
    *) echo 'BANKFLOW_BROWSER_MODE must be http or https' >&2; exit 1 ;;
esac > /etc/nginx/browser-listener.conf

cat > /etc/nginx/conf.d/default.conf <<'LOCAL'
server {
    include /etc/nginx/browser-listener.conf;
    server_name localhost;
    if ($http_host !~* "^(localhost|127[.]0[.]0[.]1)(:[0-9]+)?$") { return 403; }
    include /etc/nginx/portal.conf;
}
LOCAL

# An additional TLS-only listener, never reachable via the local Host rules.
if [ -n "${BANKFLOW_SHARED_HOST:-}" ]; then
    case "$BANKFLOW_SHARED_HOST" in
        *[!a-z0-9.-]*|.*|*.) echo "Invalid shared DNS name" >&2; exit 1 ;;
    esac
    case "${BANKFLOW_LAN_IP:-}" in
        10.*|192.168.*|172.1[6-9].*|172.2[0-9].*|172.3[01].*) ;;
        *) echo "Bind only a private IPv4 interface" >&2; exit 1 ;;
    esac
    cat >> /etc/nginx/conf.d/default.conf <<SHARED
server {
    listen 8443 ssl;
    ssl_certificate /shared-tls/cert.pem;
    ssl_certificate_key /shared-tls/key.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
    server_name $BANKFLOW_SHARED_HOST;
    if (\$http_host != "$BANKFLOW_SHARED_HOST:8443") { return 403; }
    include /etc/nginx/portal.conf;
}
SHARED
fi
