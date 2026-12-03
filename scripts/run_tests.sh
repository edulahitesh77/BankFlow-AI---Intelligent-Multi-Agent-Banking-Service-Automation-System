#!/bin/sh
set -eu
docker compose run --rm --no-deps tests python -m pytest tests -q "$@"
