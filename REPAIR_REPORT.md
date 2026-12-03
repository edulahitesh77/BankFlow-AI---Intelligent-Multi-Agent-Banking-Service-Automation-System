> Historical Phase 10 repair record. For Phase 11 commands and addresses, see [deployment](DEPLOYMENT.md).

# BankFlow AI repair report — 20 November 2026

## Root causes confirmed

- Compose set `ENVIRONMENT=production` while supplying development defaults, so `validate_security_config()` stopped backend startup. The checked-in frontend Nginx image did not proxy `/api` or `/ws`; browser calls therefore missed FastAPI. Vite also named one obsolete tunnel host.
- The worker image launched `app.messaging.consumer`, which defines processing helpers but no continuous entry point. Staff demo credentials were displayed in the UI, but the primary login database was never seeded by Compose. The old staff provisioner overwrote existing hashes.
- Fresh PostgreSQL initialization used an init script that Docker could not execute in this checkout. Historical Alembic migrations attempted to create the agent/request foreign key before its referenced table and again in a later migration. Branch records also stored hashes of public development keys.
- The frontend cheque-book payload used `cheque_leaves`, while the intake and service agents read `number_of_leaves`. Request publication failures were swallowed, allowing a request to appear submitted without broker work. JWT logout revocation was memory-only.
- The original pytest command shared the live RabbitMQ vhost. Test-only messages reached the development worker and created dead-letter entries. No existing queue or volume was purged.

## Changes made

- Docker Compose now uses a private generated `.env`, PostgreSQL 16, named volumes, health dependencies, an idempotent migration service, a running Mesa/RabbitMQ worker, and Nginx API/WebSocket proxying. Occupied host ports are selected around without stopping other containers.
- Explicit development commands provision four demo roles in the primary database and synthetic branch data in three separate databases without changing existing identities. No demo password is committed or shown in the UI.
- Migrations create and update all primary, branch, and test databases without dropping tables. A later migration reconciles only known default branch hashes and adds a persistent revoked-token table.
- The worker consumes the existing queues with manual acknowledgement, idempotency and retry logic, and resumes staff-approved requests. The customer request and correction routes now return HTTP 503 and roll back when publication fails.
- The test runner separates RabbitMQ traffic into `bankflow_test`; regression tests cover the UI cheque payload, broker failure rollback, seed idempotence, and durable logout revocation.

### Changed-file inventory

- Stack and web routing: `docker-compose.yml`, `frontend/Dockerfile`, `frontend/nginx.conf`, `frontend/vite.config.js`, `frontend/src/pages/bank/BankLoginPage.jsx`.
- Database and identity: `backend/alembic/env.py`, `backend/alembic/versions/2026_11_18_1800-92027e05a472_create_initial_banking_tables.py`, `backend/alembic/versions/2026_11_19_0310-ed58f27c40ab_create_review_correction_notification_.py`, `backend/alembic/versions/2026_11_19_0700-c3d4e5f6a7b8_add_branches_and_federation_events.py`, `backend/alembic/versions/2026_11_20_1200-e4f5a6b7c8d9_reconcile_branch_key_hashes.py`, `backend/app/migrate_databases.py`, `backend/app/database.py`, `backend/app/models/__init__.py`, `backend/app/models/revoked_token.py`, `backend/app/seed_demo.py`, `backend/seed_employee.py`, `backend/app/services/auth_service.py`, `backend/app/services/user_service.py`, `backend/app/auth/dependencies.py`, `backend/app/auth/jwt_handler.py`, `backend/app/config.py`, `backend/.env.example`.
- Agent, messaging, workflow, and federation: `backend/Dockerfile.worker`, `backend/app/messaging/connection.py`, `backend/app/messaging/consumer.py`, `backend/app/messaging/duplicate_protection.py`, `backend/app/messaging/worker.py`, `backend/app/agents/intake_agent.py`, `backend/app/agents/service_agent.py`, `backend/app/services/request_service.py`, `backend/app/routes/agents.py`, `backend/app/routes/federation.py`, `backend/app/federation/seed.py`, `backend/app/services/visualizer_service.py`, `backend/app/simulation/model.py`.
- Setup, verification, and documentation: `scripts/setup_local.py`, `scripts/run_tests.sh`, `scripts/smoke_test.py`, `scripts/ws_probe.mjs`, `tests/test_local_repair.py`, `.gitignore`, `README.md`, `DEPLOYMENT.md`, `LOCAL_SETUP_MAC.md`, `REPAIR_REPORT.md`.

## Verified in this checkout

- `docker compose up -d --build` completed; PostgreSQL, RabbitMQ, backend, worker, and frontend are running. The `migrate` service exited 0. `/health/database` returned 200. Alembic reached `e4f5a6b7c8d9` in the primary and branch databases.
- `sh scripts/run_tests.sh`: 194 passed, 96 warnings. The warnings are deprecations in Starlette/Pika and test configuration, with no failing tests. A regression check confirms database outages return HTTP 503 without leaking connection details.
- `python3 scripts/smoke_test.py`: customer registration, bad and good login, profile, account and four request submissions, staff login for employee/supervisor/admin, admin role restriction, cross-branch exchange, visualizer manifest, recovery dashboard, Nginx API routing, WebSocket monitoring, human review, escalation, correction, approval, logout, retrieval after backend/worker restart, and logout revocation after another backend restart passed. Cheque book and address requests completed; lost-card replacement and account application entered human review and completed after review/correction.
- Browser automation registered a synthetic customer, loaded the React customer dashboard, and reloaded it with its session intact.
- Direct SQL showed the primary database had persisted users, accounts, requests, audit logs and processed messages; each branch database had its own synthetic customer. A prior test run left 240 test-only messages in the development dead-letter queue; they were preserved.

## Limits and follow-up

- Unity editor execution was unavailable. Backend replay manifest and web visualizer API were exercised; use `UNITY_SETUP.md` for manual scene verification.
- The staff dashboard was exercised by live API smoke checks, but a visual browser login for staff was not performed. The customer dashboard was visually checked.
- RabbitMQ polling workers can report zero registered consumers in broker management; queue drainage and PostgreSQL status transitions were observed instead.
- The existing publisher records an event in the same SQL transaction before AMQP publication. It does not implement a fully independent transactional outbox dispatcher; a process crash between publish and commit remains a rare delivery gap. The request routes now expose broker failures and roll back instead of claiming success.
- The earlier test-only dead-letter entries remain in the local development broker. Inspect before replaying; do not bulk purge them without deciding what to retain.
