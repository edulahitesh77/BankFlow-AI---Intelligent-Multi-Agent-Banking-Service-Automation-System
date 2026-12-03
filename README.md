# BankFlow AI

A local, synthetic university project about cooperation between rule-based agents. A customer can request a cheque book, replace a simulated debit card, update a fictional address or submit an account application for staff pre-screening. There are no real financial transactions, lending decisions, trained models or external bank integrations.

## Start on macOS

Start Docker Desktop and run this from the repository or extracted package with Python 3 and OpenSSL available.

```bash
python3 scripts/setup_local.py && docker compose up -d --build
```

Setup prints the loopback HTTPS URL. It usually uses port 3000 or 3001. Before logging in, follow the [local certificate instructions](DEPLOYMENT.md#browser-trust). For Windows PowerShell, use the [Windows steps](DEPLOYMENT.md#windows). Setup creates private secrets and preserves an existing configuration and volumes. First startup downloads images and dependencies.

## Present the project

Open `/bank/login` at the printed URL. Sign in as `demo_supervisor` with `DEMO_SUPERVISOR_PASSWORD` from the private host `.env`. Choose **AI Workflow Visualizer → Demo Mode → Bengaluru → Start lesson**. Select an agent or a delivery to inspect the evidence. Choose **Replay trace** for events that finished too quickly to see.

- [Ten-minute React presentation, all 11 lessons and the customer portal](docs/ACADEMIC_DEMONSTRATION_GUIDE.md)
- [Viva questions and answers](docs/AI_VIVA_QUESTIONS_AND_ANSWERS.md)
- [Initial audit](docs/PHASE_11_INITIAL_AUDIT.md), [test results and screenshots](docs/PHASE_11_TEST_EVIDENCE.md), [changed files](docs/PHASE_11_FILES.md)

## How the parts fit

| Part | Purpose |
|---|---|
| [Python and Mesa](docs/AI_AGENT_ARCHITECTURE.md) | Six roles, four specialists, deterministic simulation ticks and a separately scheduled live path |
| [PostgreSQL and RabbitMQ](docs/AGENT_COMMUNICATION_PROTOCOL.md) | Transactional outbox, confirmed AMQPS delivery, manual acknowledgment and duplicate protection |
| [Security](SECURITY.md) | AES-256-GCM, Ed25519, Argon2id, JWT, local certificates and restricted service roles |
| [Branch federation](FEDERATION_ARCHITECTURE.md) | Bengaluru, Chennai and Hyderabad have private databases, workers and queues. A trusted gateway relays signed confirmations. |
| React, Vite and FastAPI | Customer and staff portals, protected workflow visualizer, guided lessons, live inspection and recorded traces |
| [Recovery](FAILURE_RECOVERY.md) and [performance](PERFORMANCE_EVALUATION.md) | Versioned reassignment, measured scheduling comparison and Mesa benchmarks |
| [Unity](UNITY_SETUP.md) | Optional read-only viewer for live data, downloaded runs and legacy replay files |

## Verify locally

```bash
docker compose config -q
sh scripts/run_tests.sh
python3 scripts/unity_check.py
python3 scripts/smoke_test.py
python3 scripts/phase11_check.py --outage
```

Run these in a private teaching environment. The smoke test restarts local services and uses Node with built-in WebSocket support. The outage test stops and restores the broker and Chennai worker. Omit `--outage` to leave services online. Tests append synthetic records and use a separate database and vhost for pytest. [Deployment](DEPLOYMENT.md) explains the trust boundary, inspection and safe shutdown.
