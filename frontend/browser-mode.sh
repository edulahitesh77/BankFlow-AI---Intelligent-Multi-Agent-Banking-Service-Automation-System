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
