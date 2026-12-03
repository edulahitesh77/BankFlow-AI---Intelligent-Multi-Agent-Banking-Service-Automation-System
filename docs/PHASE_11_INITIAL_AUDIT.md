# Phase 11 entry audit · 3 December 2026

Requested upstream HEAD and local parent both resolved to `96a66afbc8aa1bb577127969f59f17d431a2b6a4`. Local origin is the bm24137 fork. The earlier uncommitted login/startup repair is preserved at `2b891fd`. Before Phase 11, `sh scripts/run_tests.sh` on that repaired Docker stack passed 194 tests with 96 warnings in 15.26 s. The baseline includes the earlier repairs.

| Area / sources under backend/app unless stated | Observed at entry | Required change |
|---|---|---|
| Customer, Intake, Request, Verification, Service, Supervisor in agents/ | Rules, four skills, notifications and review gates exist. Intake can refer before account checks. Verification ignores missing accounts and gateway exceptions. Assignment is held in memory. | Recheck prerequisites and approval at fulfillment, persist ownership and fence versions. |
| simulation/model, agent_registry, scheduler, state_machine, performance_evaluator | Direct staged ticks sweep all requests and overwrite registry. Benchmarks simulate ticks. | Isolate deterministic inputs and live records, compare identical workloads. |
| messaging/worker, consumer, queues, routing | Upstream worker lacked lifecycle. Local repair polls and directly sweeps VERIFIED rows. Extra bindings reach the same handler. | Register authorized consumers and emit explicit review event. |
| messaging/publisher, retry, dead_letter, duplicate_protection, models/processed_message | JSON over AMQP, optional routing, publish after flush before commit. Global message ID, helper commits, reconstructed replay. | Encrypted transactional outbox, receipt per subscriber, bounded retries, confirmed routing and manual ACK after commit. |
| models/, alembic/versions | Eight migrated databases, shared superuser, editable audit history, no nonce ledger or explicit KYC. | Additive schema and grants. Preserve existing rows and encryption key. |
| auth/, config, services/request_service, main | Argon2id, JWT, revocation, role checks, request limits and AES fields exist. Development defaults, incomplete field coverage, raw validation errors and WS query tokens. | Keep controls, minimize data and restrict logs and credentials. |
| federation/{gateway,security,seed}, routes/federation | Secret comparison with implicit fallback, direct DB reads, account existence and customer lookup substituted for confirmation. Non-atomic duplicate query, no destination receipt. | Signed request and response, HTTPS branch services, atomic nonce claims, positive identity, eligibility and KYC evidence, audit reconciliation. |
| frontend/src/pages/bank/components/visualizer and services/visualizer_service | Hardcoded TLS, trajectories, recovery and security outcomes. Real requests and replay also available. | Separate measured events from illustration. Restrict synthetic controls. |
| unity-dashboard/Assets/Scripts, simulation/exporter | Replay and polling source exist without delivery evidence. The scene has placeholder script IDs without matching metadata. | Extend JSON and inspection, distinguish recorded vs live. |
| Compose, Dockerfiles, scripts, docs | HTTP/AMQP and public host bindings. Local login fix already working. | Local CA, TLS, separate runtime accounts and accurate startup guide. |
| tests/ | Communication tests invoke agents manually. Several tests expect unsigned exchange or fabricated success. | Keep deterministic tests, replace insecure expectations and add real broker and branch checks. |

## Cross-check of the external findings

| Findings | Disposition in the reviewed paths | Phase 11 implementation |
|---|---|---|
| 1–2 | Confirmed plaintext serialization and lack of verified AMQP TLS. | [Envelope and TLS](MESSAGE_ENCRYPTION_AND_SECURITY.md) |
| 3–5 | Confirmed direct Mesa stages and direct-call tests. The local repair added a polling worker, which still lacked registered live consumers. | [Execution modes](AI_AGENT_ARCHITECTURE.md), [live delivery](AGENT_COMMUNICATION_PROTOCOL.md) |
| 6–8 | Confirmed publish-before-commit, global duplicate handling and ambiguous acknowledgments. | Outbox dispatcher, subscriber-specific inbox, append-only receipts and bounded retry |
| 9–11 | Confirmed implicit secret use, absence of a canonical MAC and cross-database credentials. | [Signed branch service boundaries](MULTI_BRANCH_FEDERATION.md) |
| 12–14 | Confirmed incomplete failure gates, existence checks and missing destination evidence. | Separate confirmation bit, ownership/KYC/service checks, durable nonce and receipt journals |
| 15–17 | Confirmed preset outcomes, weak defaults and operational claims extending beyond measured evidence. | Generated identities, live observations and [test evidence](PHASE_11_TEST_EVIDENCE.md) |

Additional review found that a customer correction could remove a previous security referral, staff notes could reach customer notifications, and benchmark referrals could be counted as completions. The new guards preserve the referral, keep internal notes out of notifications and separate completion and referral counts.
