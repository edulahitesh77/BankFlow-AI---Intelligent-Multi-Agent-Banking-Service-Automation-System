# BankFlow AI: local setup on an Apple Silicon Mac

This application is an educational simulation. Use synthetic names, accounts, and requests only.

## 1. Prerequisites

Install Docker Desktop for Mac and start it. You also need Python 3 and Node.js 20 or newer for the optional live smoke test. The application and pytest dependencies run inside Docker.

Open Terminal in the repository root, then run:

```sh
python3 scripts/setup_local.py
docker compose up -d --build
docker compose ps -a
```

The setup script creates a private, Git-ignored `.env` with random database, broker, encryption, JWT, federation, and optional demo passwords. It never replaces an existing `.env`; retaining that file is necessary to read previously encrypted data and connect to existing volumes. It chooses alternate host ports when another service already occupies the defaults. Compose creates missing databases, applies Alembic migrations, waits for PostgreSQL and RabbitMQ health, then starts the API, worker, and Nginx frontend. The `migrate` service should exit with code 0.

If the setup script reports that both candidate ports for a service are occupied, inspect listeners with `lsof -nP -iTCP -sTCP:LISTEN`, then set a free value for that service's `*_HOST_PORT` in `.env`. Do not stop unrelated processes or remove volumes.

## 2. Optional synthetic demo accounts

Run these after the stack is healthy:

```sh
docker compose exec -T backend python -m app.seed_demo
docker compose exec -T backend python -m app.federation.seed
```

Both commands are development-only and idempotent. They preserve existing passwords and profiles. The first creates these primary-database identities:

| Portal | Username | Employee ID | Password variable in private `.env` |
| --- | --- | --- | --- |
| Customer | `demo_customer` | — | `DEMO_CUSTOMER_PASSWORD` |
| Bank employee | `demo_employee` | `EMP-DEMO-001` | `DEMO_EMPLOYEE_PASSWORD` |
| Supervisor | `demo_supervisor` | `EMP-DEMO-002` | `DEMO_SUPERVISOR_PASSWORD` |
| Administrator | `demo_admin` | `EMP-DEMO-003` | `DEMO_ADMIN_PASSWORD` |

To read the passwords locally, run `grep '^DEMO_.*_PASSWORD=' .env` in a private Terminal window. Do not paste that output into a ticket, commit it, or share the `.env` file. Bank employees can log in by username or Employee ID. The second command seeds synthetic Bengaluru, Chennai, and Hyderabad datasets in their own databases; branch-only identities do not log in through the primary API.

## 3. Open the application

Read `FRONTEND_HOST_PORT`, `BACKEND_HOST_PORT`, `POSTGRES_HOST_PORT`, and `RABBITMQ_MANAGEMENT_HOST_PORT` from `.env`. The URLs are:

| Destination | URL |
| --- | --- |
| React application | `http://localhost:<FRONTEND_HOST_PORT>/` |
| Customer registration | `http://localhost:<FRONTEND_HOST_PORT>/customer/register` |
| Customer login | `http://localhost:<FRONTEND_HOST_PORT>/customer/login` |
| Staff login | `http://localhost:<FRONTEND_HOST_PORT>/bank/login` |
| API documentation | `http://localhost:<BACKEND_HOST_PORT>/docs` |
| Database health | `http://localhost:<BACKEND_HOST_PORT>/health/database` |
| RabbitMQ management | `http://localhost:<RABBITMQ_MANAGEMENT_HOST_PORT>/` |

For the checkout verified on 20 November 2026, another stack occupied the default ports, so these are `http://localhost:3001/`, `http://localhost:8001/docs`, `http://localhost:8001/health/database`, and `http://localhost:15673/`. Your ports may differ. RabbitMQ management uses username `bankflow` and the `RABBITMQ_PASSWORD` value in `.env`.

Register a new customer on the registration page or use the optional customer demo account. Sign in to the staff page with the corresponding demo username or Employee ID and password. A regular employee can open staff routes; the administrator alone can open `/api/bank/admin/*`.

## 4. PostgreSQL and migrations

The primary database `bankflow_ai` stores API identities, customer and employee profiles, synthetic accounts and requests, reviews, corrections, notifications, audit and agent events, idempotency, failures, federation registry/events, and revoked JWTs. `bankflow_ai_blr`, `bankflow_ai_che`, and `bankflow_ai_hyd` store isolated branch simulation records. `bankflow_ai_test`, `bankflow_ai_test_blr`, `bankflow_ai_test_che`, and `bankflow_ai_test_hyd` are reserved for pytest. All are in the named `postgres_data` Docker volume.

To inspect data safely:

```sh
docker compose exec -T postgres psql -U bankflow -d bankflow_ai -c 'SELECT version_num FROM alembic_version;'
docker compose exec -T postgres psql -U bankflow -d bankflow_ai -c 'SELECT id, username, role FROM users ORDER BY id;'
docker compose exec -T postgres psql -U bankflow -d bankflow_ai -c 'SELECT request_id, request_status FROM requests ORDER BY id DESC LIMIT 10;'
```

To rerun creation of any missing branch or test database and apply pending migrations without dropping data:

```sh
docker compose run --rm migrate
```

## 5. Tests and demonstration

```sh
sh scripts/run_tests.sh
python3 scripts/smoke_test.py
```

The test script uses separate PostgreSQL test databases and a dedicated `bankflow_test` RabbitMQ vhost. The smoke test uses the running local application, creates synthetic records in the development database, verifies customer and staff flows plus WebSocket, then restarts the API and worker to check persistence. It requires Node.js 20 or newer for the WebSocket probe. It does not delete its synthetic records.

To view broker queue state:

```sh
docker compose exec -T rabbitmq rabbitmqctl list_queues name messages consumers
```

The worker uses polling (`basic_get`), so RabbitMQ may show `consumers=0` even while messages are being processed. Inspect `docker compose logs --tail=80 agent-worker` and request statuses as well. Existing dead-letter messages remain until an authorized operator reviews them.

## 6. Stop and restart without losing data

```sh
docker compose down
docker compose up -d --build
```

Never add `-v` to the stop command unless you intentionally want to delete both named data volumes. Do not change `DATA_ENCRYPTION_KEY` in `.env` while keeping existing encrypted records.

If login fails, check `docker compose ps -a`, `docker compose logs --tail=80 backend migrate`, the database health URL, and whether you ran the optional demo seed. Customer self-registration does not require seeding. If a port binding fails, choose an unused `*_HOST_PORT` in `.env` and rerun `docker compose up -d`; do not terminate other applications. If credentials in `.env` were changed after PostgreSQL or RabbitMQ volumes were initialized, restore the original local values instead of deleting the volumes.

Unity was not executed on this Mac verification. To verify it manually, open `unity-dashboard` in a compatible Unity editor, run the `BankFlowDashboard` scene, load a replay manifest from the backend visualizer endpoint or the sample JSON in `unity-dashboard/Assets/Data`, and compare the displayed agents, requests, and event timeline with the API response. See `UNITY_SETUP.md` for the project-specific editor steps.
