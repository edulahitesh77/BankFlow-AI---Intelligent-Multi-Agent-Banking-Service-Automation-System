#!/bin/sh
# Browser only. Uses an isolated profile without changing system trust.
set -eu
cd "$(dirname "$0")/.."
host=$(sed -n 's/^BANKFLOW_SHARED_HOST=//p' .env.shared.local)
case "$host" in
    ""|*[!a-z0-9.-]*) echo "Check .env.shared.local"; exit 1 ;;
esac
profile="$HOME/Library/Application Support/BankFlow Classroom"
umask 077
mkdir -p "$profile"
open -na 'Google Chrome' --args --user-data-dir="$profile" "https://$host:8443/customer/login"
