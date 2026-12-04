# Local security model

Use fictional data only. The local Docker host, its private network, PostgreSQL owner and migration job are trusted. This is a teaching system without a production hardening assessment.

| Control | How to verify it |
|---|---|
| Passwords and sessions | Argon2id stored hashes. JWT signature, expiry, active user, current role and persisted revocations are checked. Run the customer and staff login, logout and restart checks in `scripts/smoke_test.py`. |
| Access | Customers see their own records. Bank employees inspect operations and may request information or refer work. Human approval requires supervisor or administrator privileges. Classroom writes also require development mode and `DEMO_ENABLED=true`. Administration requires an administrator. |
| Entry points | Unencrypted HTTP/WS by default or optional HTTPS/WSS via loopback Nginx with verified upstream TLS, body limit and security headers. The browser uses secure cookies and a bearer token held in local storage. Monitoring sends the token as a WebSocket subprotocol. An untrusted browser extension or script could access local storage. |
| Abuse controls | Account login attempts are rate-limited in process memory. Service-specific input validation and fixed validation errors minimize echoed data. This local limiter resets on restart. |
| Sensitive fields | AES-256-GCM protects selected request fields such as address, applicant name, email, phone and notes. Display and lookup fields in other tables may remain readable. Only submit synthetic data. |
| [Agent protocol](docs/MESSAGE_ENCRYPTION_AND_SECURITY.md) | Recipient AES keys, signed envelopes, exact payload policies and authenticated OpenSSL/Pika connections. The UI shows negotiated TLS from the worker or per-delivery socket. |
| [Federation](docs/MULTI_BRANCH_FEDERATION.md) | Purpose-specific HMACs, verified HTTPS and independent source, destination and gateway receipts. |
| Audit | Ordinary live application roles cannot update, delete or truncate audit logs, agent events, federation events, receipts or review records. The owner remains privileged. There is no cryptographic tamper-evidence chain. |

## Accounts and network

By default the portal and HTTPS broker management service are published only on loopback. The optional [classroom overlay](docs/SHARED_BANKFLOW_SETUP.md) adds a hostname-restricted HTTPS/WSS portal on one private LAN interface. AMQPS requires a trusted server certificate and DNS name. RabbitMQ authenticates clients by password, without mutual TLS. Each dispatcher can publish only to its pool's live exchange. Consumers read only its live queues. The observer is distinct and cannot publish. The isolated test vhost permits topology creation. A local administrator manages the broker.

PostgreSQL traffic uses password authentication **without TLS** inside the private Compose network. Database `CONNECT` permissions separate live pools. Each dispatcher has limited outbox delivery updates and runtime telemetry access. Branch execution roles have access to their own business tables. Internal RabbitMQ diagnostic and metrics listeners are not exposed on the host. Do not put untrusted containers on this network.

## Operating rules

Keep `.env`, `.phase11`, volume backups and bearer tokens private. Never show resolved `docker compose config` or process environments during a presentation. Use `docker compose config -q`. The CA is local, and trust installation is a manual decision. Inspect the issuer and fingerprint before trusting it. Remove local trust when finished. On Windows enforce user-only directory access through the host ACL.

Set `DEMO_ENABLED=false` to disable teaching controls and automatic seeding. Existing demo accounts and history survive. This switch alone cannot convert the environment into a production service. The supervisor UI distinguishes measured activity from configuration and function checks. A field encryption round trip tests that function. It says nothing about the coverage of historical records. Stream availability can change after the most recent measurement.

[Deployment](DEPLOYMENT.md) · [Test evidence](docs/PHASE_11_TEST_EVIDENCE.md)
