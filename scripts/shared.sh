#!/bin/sh
# Use the existing Compose project, credentials, role files and volumes.
set -eu
cd "$(dirname "$0")/.."
exec docker compose --env-file .env --env-file .env.shared.local \
    -f docker-compose.yml -f docker-compose.shared.yml "$@"
