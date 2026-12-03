# Phase 11 test record

3 December 2026 · macOS on Apple Silicon · Docker Compose · PostgreSQL 16 · RabbitMQ 4 · Python 3.12 container · Vite production build · Chrome. All records are synthetic.

## What was run

| Check | Observed result |
|---|---|
| Upstream and local parent | `96a66afbc8aa1bb577127969f59f17d431a2b6a4`. Earlier local repairs preserved in `2b891fd040518f01280434fca59bbbd3f43be23f`. |
| Repaired baseline | `sh scripts/run_tests.sh`. 194 passed, 96 warnings, 15.26 s. |
| Phase 11 suite | `sh scripts/run_tests.sh`. 223 passed, 0 failed, 0 skipped, 96 warnings, 16.67 s. Warnings include Starlette/httpx, the HTTP 422 alias and Pika BlockingConnection deprecations. |
| Configuration and build | `docker compose config -q` succeeded. `docker compose up -d --build` built the backend and production React assets. Vite completed in 3.21 s with a large-chunk warning. |
| Empty and existing databases | Upgraded all eight existing databases without removing old volumes. A separate temporary project, with a different image tag, keys and empty in-memory PostgreSQL and broker mounts, completed fresh migration, login and a signed federated request. The isolated run was `RUN-938721b40ece4c05`. |
| Customer and staff portals | `python3 scripts/smoke_test.py` passed registration, login, customer isolation, protected roles, four services, referral/correction/approval, Nginx, WSS and persisted logout across restart. |
| Live acceptance | `python3 scripts/phase11_check.py --outage` passed normal, concurrent, correction, referral, failed-worker recovery, paired workload, staged encryption and three-branch federation with actual service stops. |
| Web presentation | `node scripts/browser_check.cjs` with Playwright and installed Chrome. An independent temporary browser pinned the local frontend public key. Exercised login, normal lesson, agent inspection, trace, replay download, recovery, tampering, federation and Mesa view. Screenshots reviewed visually. |
| Unity | `python3 scripts/unity_check.py` checked 11 app-owned script references, the build scene ID and two JSON files against the schema. Live acceptance also compared exported event IDs, delivery statuses, referrals, recovery and federation with the actual records. |
| Mesa performance | `docker compose exec -T blr001 python -m app.simulation.performance_evaluator`. 14 runs, 590 submitted, 415 completed, 175 referred for human review, 0 failed, 39 federation observations. |

A transitional regression run had one failure when the wording of a schema rejection changed. The error is now a fixed forbidden-payload message with no field values. The complete suite was rerun. Existing assertions that accepted unsigned federation, plaintext replay or automatic approval were replaced with checks for refusal and fresh verification.

## Acceptance evidence

| Question | Observation and where to reproduce it |
|---|---|
| Does RabbitMQ drive the workflow? | Live checks create forms through HTTPS and wait for committed deliveries, actors and ACKs. No downstream agent calls from the test. Eight normal deliveries include independent customer and supervisor copies of one completion. |
| Are the broker bytes protected? | `tests/test_message_broker.py` publishes and reads a real AMQPS frame. `tests/test_phase11.py` tests canonical bytes, payload minimization, nonce advancement across rollback and all forbidden role/group routes. The deployed consumer requires the exact committed digest. |
| What happens to modified input? | Modified ciphertext, nonce or signature returned `INVALID_SIGNATURE`. A signed wrong-key envelope returned `INVALID_GCM_TAG`. Wrong group returned `UNAUTHORIZED_ROUTE`. A later version returned `FUTURE_VERSION`. No downstream business effect occurred. |
| Do retries and independent subscriptions work? | A duplicate counted once at intake. Two PostgreSQL sessions racing a service row produced one completion and one duplicate receipt. A transient fault recovered on retry. Exhaustion reached a confirmed encrypted dead letter and an authorized replay recovered it. |
| Does rotation preserve pending work? | Staged `RUN-be309e91957441b9` under the old generation. Rotated message keys and signing identities, rebuilt, published the held envelope and observed completion. |
| Is TLS measured? | All three pool workers reported TLSv1.3. The broker listener check showed `amqp/ssl` on 5671 and HTTPS on 15671, without a plaintext AMQP listener. Gateway and destination report their negotiated socket versions. |
| Can workers read another database? | Each of four live application logins tried the three other live databases. PostgreSQL denied all 12 connections. All 16 no-row DELETE attempts on protected tables were denied. Privilege queries also verified append-only audit access. |
| Can missing or negative evidence pass? | Missing signature on the staff exchange returned 403. Missing local account, wrong owner, unknown branch, expiry, negative KYC, negative eligibility and inactive account follow refusal paths. An authorized negative federation response did not fulfill the request. |
| Can replay win twice? | Two simultaneous signed HTTPS submissions with the same nonce produced one destination proof and one `REPLAY`. The valid round trip's three receipt IDs were matched against independent source, destination and gateway records. |
| Can teaching controls bypass people? | Customer and employee POSTs to the encryption lab returned 403. After a lost-card correction, the employee could not approve. Supervisor approval allowed fresh verification. Application pre-screening also required review. |
| What survives real outages? | A committed delivery remained pending when RabbitMQ stopped and completed after restart. Chennai going offline caused rejection. After restart the missing receipt reconciled and the request stayed rejected. |

### Final integration run IDs

| Check | Local ID |
|---|---|
| Bengaluru, Chennai, Hyderabad | `RUN-3ded7c3073d34c92`, `RUN-b907765b8b67429e`, `RUN-b252e4d2d50346b0` |
| Review hold, reassignment | `RUN-fca94704322b46f7`, `RUN-501738a4859f41ed` |
| Concurrent nonce reservation | `RACE-fce11938047c4ef7be0ad53568e959cf` |
| Broker outage | `RUN-35640d4c8ed04b53` |
| Real destination outage and reconciliation | `RUN-2db74494a92f45b8` |

After the final run, an administrator login retrieved the security status over HTTPS. Stored Argon2id hashes, the field round trip, a 256-bit field key and the configured rate limiter were observed. A staff token sent as a URL parameter could no longer open the WebSocket.

### Repeatable observations

The [recorded live trial](../experiments/phase11-live.json) preserves the per-delivery trace and measurements. For `RUN-ee23812dd4b84662` the mean outbox-to-processing latency was 123.87 ms across eight deliveries. Mean seal time was 470.93 μs. Mean verify/open time was 1,119.32 μs. Recovery of an injected owner failure took 137.57 ms. The two recorded federated proofs took 27.75 and 20.19 ms. These figures include implementation and database work.

| Schedule for `RUN-09f6c085f1af46d4` | Completed | Mean ms | P95 ms | To assignment ms | Requests/s | Owner occupancy |
|---|---:|---:|---:|---:|---:|---:|
| FIFO | 6/6 | 855.90 | 1,441.09 | 611.17 | 4.16 | 33.90% |
| Least loaded | 6/6 | 1,021.10 | 1,568.71 | 747.80 | 3.82 | 34.79% |

FIFO had lower mean and P95 in this trial. [Definitions and limitations](../PERFORMANCE_EVALUATION.md) explain the fixed order and small sample. [Full Mesa matrix](../experiments/phase11-mesa.csv) records the separate tick-driven experiments.

## Screenshots

[Guided lesson](phase11-demo.png) · [Agent decision](phase11-agent.png) · [Encryption rejection](phase11-lab.png) · [Federation receipts](phase11-federation.png) · [Owner recovery](phase11-recovery.png)

## Limits

The Unity editor and Windows runtime were unavailable. C# compilation, Unity rendering and live polling, Windows setup, interactive certificate installation and a separate human-led browser session remain unverified. Browser evidence comes from automated Chrome with visual inspection. The broker and branch outage checks were real. Dashboard fault controls are scoped simulations. No production load, full disaster recovery, privileged-host compromise or financial accuracy evaluation was performed.

[Entry audit](PHASE_11_INITIAL_AUDIT.md) · [Changed files](PHASE_11_FILES.md) · [Teaching guide](ACADEMIC_DEMONSTRATION_GUIDE.md)
