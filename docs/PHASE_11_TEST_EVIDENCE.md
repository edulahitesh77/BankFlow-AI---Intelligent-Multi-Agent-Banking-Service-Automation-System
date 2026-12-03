# Phase 11 test record

3 December 2026 · macOS on Apple Silicon · Docker Compose · PostgreSQL 16 · RabbitMQ 4 · Python 3.12 container · Vite production build · Chrome. All records are synthetic.

## Portable browser mode

Based on approved commit `71eb4fbb801e5f10e22e7fd8879eebe79a7ee167`. Earlier HTTPS screenshots and browser pinning results below are historical. The launcher and current Chrome check use no browser security exceptions.

| Check | Observed on macOS |
|---|---|
| Startup and regression | Mac launcher, repeat start, Compose validation and Vite production build passed. Full pytest passed 229 tests with 94 existing warnings. All 60 pre-existing MAIN request rows through ID 61 remained present after startup. |
| Loopback | `python3 scripts/portable_check.py` passed four checks for port choice, reservation, binding and HTTP routes including foreign Host and Origin refusal. The Mac's LAN IP did not accept a connection on port 3001. |
| Chrome | `scripts/browser_check.cjs` ran with normal browser trust. All four demo roles signed in and out. Cookie-only identity checks passed with Secure, HttpOnly and SameSite=Lax. Chrome received WS monitoring frames. All 11 lessons, encrypted lab, recovery restart and replay export passed. |
| Live services | `python3 scripts/smoke_test.py` and `python3 scripts/phase11_check.py` passed registration, four workflows, staff approval, signed HTTPS federation, isolation and rejection of altered encrypted messages. All three pools reported RabbitMQ TLS 1.3. |
| Empty installation | A disposable stack with empty databases and container-generated certificates chose 3002 while 3001 was in use. HTTP login and signed federation completed in RUN-5812191d9ec64a1e. Switching that stack to HTTPS passed CA-verified portal smoke and WSS. No host trust changes. |

Windows launcher execution and browsers other than Chrome remain unverified. The optional HTTPS check used a client trusting the local CA. The default HTTP/WS browser connection is unencrypted. Internal backend TLS verification and agent security remain enabled.

## Closure checks after independent review

The parent is `55e1d99eed3a096e6cd3f9f097b55e99d45983c8`. Earlier results and screenshots below describe the reviewed implementation.

| Check | Observation |
|---|---|
| Full pytest | 229 passed in 11.27 s, 94 warnings. Six new cases cover intake, assignment, approval delivery, verification, service and a notification after completion. HTTP 413 and 422 now use stable numeric codes. Remaining warnings concern the Starlette test client and Pika BlockingConnection. Allow for a transport migration before Pika 2.0 and avoid slow blocking callbacks. |
| Build and setup | Compose configuration and production Vite build passed with a large-chunk advisory. An isolated disposable install with empty databases ran migrations, supervisor login and signed federation to completion (RUN-2187c9cbbd8b4e56). Existing volumes were retained. No schema change was needed. |
| Live acceptance | All three branch pools, signed receipts, negative and replay checks, encrypted delivery, exclusive reassignment, human holds, database isolation and duplicate suppression passed. Exhaustion produced a confirmed dead letter, human hold and successful authorized intake restart. Portal smoke covered all four workflows, roles, WSS and restart persistence. |
| Actual outages | Broker restart preserved RUN-39be7b0ad2c7476a. The Chennai outage denied RUN-0bff5bfea36e46ef. Reconciliation restored its receipt without reversing the rejection. |
| Chrome | All 11 React lessons, six role inspectors, worker selection, encrypted lab, Recovery restart, replay export and Mesa view ran at 1280 × 800. The smoke script checks viewport width and leaves existing screenshots untouched. |
| Unity | No compatible editor found. Eleven script links, scene ID, both recording schemas and the federation counts passed static checks. C# compilation, live polling and animation remain unverified. React is the primary demo. |

Two intermediate live checks saw only one owner when workload sharing followed an injected failure. The sharing lesson now prefers idle workers used least in its own run. Acceptance tests sharing before the failure drill and still requires two distinct owners. Allow workers to recover before repeating the experiment.

In RUN-e432e92115524912 both policies completed 6/6. FIFO measured 1,403 ms p95, 4.26 requests/s and 34.9% occupancy. Least-loaded measured 1,477 ms, 4.05 requests/s and 31.4%. These sequential local samples cannot establish superiority. PostgreSQL traffic is unencrypted inside the trusted local network. Use synthetic data only.

## Earlier verification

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
