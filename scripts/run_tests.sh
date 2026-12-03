#!/bin/sh
set -eu

# The test suite uses separate PostgreSQL databases and a separate RabbitMQ vhost.
if ! docker compose exec -T rabbitmq rabbitmqctl list_vhosts --silent | grep -qx bankflow_test; then
  docker compose exec -T rabbitmq rabbitmqctl add_vhost bankflow_test
fi
docker compose exec -T rabbitmq rabbitmqctl set_permissions -p bankflow_test bankflow '.*' '.*' '.*'
docker compose run --rm --no-deps -e RABBITMQ_VHOST=bankflow_test -v "$PWD/tests:/app/tests:ro" -v "$PWD/pytest.ini:/app/pytest.ini:ro" backend python -m pytest tests -q "$@"
