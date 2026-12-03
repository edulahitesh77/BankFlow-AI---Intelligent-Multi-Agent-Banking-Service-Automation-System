# Present BankFlow to the faculty

## Set up before class

1. Start Docker Desktop. In Terminal in the project folder, run the command below. Windows users can use [PowerShell](../DEPLOYMENT.md#windows).
2. Follow the [browser trust steps](../DEPLOYMENT.md#browser-trust). Open the HTTPS URL printed by setup, then `/bank/login`. Check `/health/database` if startup seems slow.
3. Off screen, sign in as `demo_supervisor` using `DEMO_SUPERVISOR_PASSWORD` from the private `.env`. Never project secrets. In a separate browser profile, optionally sign in to the customer portal as `demo_customer`.
4. Select **AI Workflow Visualizer → Demo Mode** and **Bengaluru · BLR001**. Check **LIVE**, the worker report time and the actual number of healthy agents. If no controls are visible, check the role, branch, teaching flag and development environment.

```bash
python3 scripts/setup_local.py && docker compose up -d --build
```

Explain the experiment in one sentence. “Each rule-based agent reads an authorized event and the current request, makes a bounded decision and records what the next agent may do.”

## Ten-minute classroom sequence

Use React on the MacBook. Keep the Lesson selector in view and scroll down for evidence. Prepare a recorded trace in case a live dependency is unavailable and identify it as recorded before playing it.

| Time | Show and explain |
|---|---|
| 0–1 min | Start lesson 1. The objective is to coordinate synthetic banking work while keeping sensitive decisions under staff control. The agents choose actions using explicit rules. They do not learn from these runs. |
| 1–3 min | Open the six role tiles. Customer submits, Intake checks fields, Request takes exclusive ownership, Verification checks eligibility, Service checks the gate again and Supervisor watches for failures. Follow one input through rules, decision, reason and output. In lesson 2 switch Request instances. Idle owners used least within this run get preference. |
| 3–4 min | Run lessons 4 and 5. Show the actual ciphertext, RabbitMQ receipt and next event. AES-256-GCM hides and authenticates the payload. Ed25519 verifies the sender's signature. Change a signed byte and show rejection without fulfillment. |
| 4–6 min | Run lessons 6–8. Match the source, gateway and destination receipts. Bengaluru, Chennai and Hyderabad have separate pools. HMAC authenticates branch calls. Show the invalid signature and repeated nonce refusals. Identify function-level probes separately from live exchanges. |
| 6–8 min | Lesson 9 injects a worker failure. Follow the new owner and version. Lesson 10 stops a lost-card request for a human. Explain why restarting intake after exhausted retries cannot grant service approval. |
| 8–10 min | Start lesson 11. While it runs, distinguish live events, injected faults and recorded trace playback. Wait for both six-request cohorts, read their p95 latency and throughput, and compare owner occupancy. Report this run only. One small sequential experiment cannot establish a general winner. |

## Navigate a run

Select a numbered lesson, then **Start lesson**. **Run again** gets a new ID. **Next lesson** changes the selection. **Pause view** freezes the screen while processing continues. **Reset view** clears the selection without deleting history. The branch fixtures are separate from the customer portal. Copy the run and request IDs if you want to find them later.

Click a request badge to filter deliveries. Click again to clear. Open an agent role and select an instance. Its current state and counters describe the pool now. Its latest input and output describe evidence in this window. Use **Filter messages for this agent**, or type a request ID or event. Clear the filter for the full trace. Click **Replay trace** to step through recorded deliveries in creation order. Stop on any row. This playback creates no requests.

## Eleven guided lessons

| Lesson | What to do after starting | What to show and explain |
|---|---|---|
| 1 · From submission to service | Click **Replay trace**. Select each role in turn. | Intake classifies, a worker owns v0, verification checks it, the cheque specialist acts, customer and supervisor receive separate completion deliveries. Look for one completion ID and two subscribers. |
| 2 · Share the workload | Filter `REQUEST_ACCEPTED`. Compare senders, then click **Request** and change instance. | Distinct simultaneous requests can have different owners. An agent can be busy or already released by the time the screen refreshes. Check recorded bindings and counts. |
| 3 · Correct an incomplete request | Wait for `NEEDS_CORRECTION`. Click **Resubmit 50 leaves**. | A missing field stops intake. Compare v0 with v1 and the same correlation. |
| 4 · Protect a message | Compare permitted content, ciphertext and the recipient receipt. | This lesson sends immediately. Use Security Operations below for a hold between encryption and publication. |
| 5 · Detect tampering | Select the intake row. | Look for `INVALID_SIGNATURE`, a rejected delivery and no fulfillment. The business row stays NEW because the isolated envelope produced no change. |
| 6 · Verify across branches | Keep Bengaluru as source. Look at the exchange and the request outcome. | Chennai confirms ownership, KYC and service eligibility. Follow all three audit IDs. The specialist may obtain a second fresh proof. |
| 7 · Reject an unauthorized branch | Inspect the gateway verification result. | An invalid synthetic signature prevents destination access. No destination ID is expected. |
| 8 · Block a replay | Expand **Original exchange**. | Same signed nonce, first result and then `REPLAY`. The second attempt cannot repeat the destination query. |
| 9 · Recover a failed worker | Filter `REQUEST_ACCEPTED`, then inspect the failure line. | Compare owners and versions. Look for reassignment, actual recovery time and a single completed business action. A delayed old event may be rejected as stale. |
| 10 · Defer to a human | Inspect the lost-card referral. | The teaching branch stops at `HUMAN_REVIEW`. There is no lesson button that grants approval. Use the portal procedure below to show a person deciding. |
| 11 · Compare scheduling policies | Wait for both 6/6 summaries. | Read mean, P95, time to assignment, requests/s and occupancy. Both policies processed six identical cheque requests with the same gates. Explain what the measurements support. |

## Identify every agent

In lesson 1 open **Customer**, **Intake**, **Request**, **Verification**, **Service** and **Supervisor**. For Request, select the code that sent `REQUEST_ACCEPTED`. For Service, select `ServiceAgent_CHEQUE_BOOK`. Read the rules evaluated, reason, selected subscriber and result together. Select a delivery to show causation, version, time, TLS, queue, ACK, retries and latency. Select the failed owner in lesson 9 to see its recovery history. A dash means evidence is unavailable in this view.

To exercise all four service specialists, use the ordinary portal with synthetic forms.

1. As `demo_customer`, open **My Accounts** and generate a fictional savings account if the list is empty.
2. Open **New Service Request**. Request 50 cheque leaves with **Standard Postal**. Request **Damaged Card** replacement. Submit an address change using a fictional street, city, state, postal code and reason. Submit an account application with fictional contact details, savings type and branch preference.
3. In **My Requests → Track Request**, note each request ID. A pre-screening application must stop for review. Submit a separate **Lost Card (simulation only)** request to show a security-sensitive referral.
4. As `demo_supervisor`, open **Human Review → Inspect** for the matching ID. Use **Record Decision → Complete Review (Concur)**, enter an internal synthetic note and click **Confirm Decision** only for the fixture you intended to authorize. The request returns to assignment for verification. An employee can ask for more information or escalate and cannot grant approval.
5. To demonstrate correction under review, choose **Require Additional Info** first. Resubmit the corrected card through the customer portal. Review is still required for the new version. Approve it as supervisor.
6. In the visualizer choose **Customer portal · MAIN** and filter by each request ID. Open **Service** and switch among the cheque, debit card, address and application instances. Use recent requests because this view has a bounded history.

## Inspect an encrypted message

1. Open **Security Operations**. Select Bengaluru. Start with **New cheque fixture**, or choose a recent processed synthetic intake delivery. Copying brings over only the service type into a new fixture.
2. Choose **Unmodified message → Encrypt fixture**. The status is `HELD`. Show the allowed event, key ID, fresh nonce, ciphertext and 128-bit tag length. The secret keys are unavailable here.
3. Click **Publish to RabbitMQ**. Open `REQUEST_CREATED` in the communication table. Read the actual actor, rule checks, ACK, seal/open durations and receipt. Follow classification through fulfillment.
4. Repeat with **Modified ciphertext**, **Modified nonce** or **Invalid signature**. Each should fail signature validation. **Wrong encryption key** tests the GCM tag. **Unauthorized recipient** tests routing. **Future version** tests the business guard after opening the envelope.
5. **Duplicate delivery** should increase duplicate suppression without adding a second effect. **Transient failure** retries. **Retry exhaustion** ends in a confirmed encrypted dead letter. Select **Staff action required · inspect retry limit** and then **Authorize restart from intake**. Compare the old dead letter with the new version and its causation ID.
6. Scroll to **Security evidence**. Read the evidence label and timestamp. The check selector distinguishes a password or JWT function test, an authorization dependency and a live HTTPS branch exchange. The login and protected-route smoke test covers actual endpoints.

## Inspect federation

1. Open **Federation**. Select **Bengaluru**, **To Chennai**, **Service eligibility confirmation**, **valid** and **Send fixture**.
2. Follow source → gateway → destination → gateway → source. Inspect both TLS versions, proofs, HMAC, nonce reservation, boolean result, latency, correlation and three receipt IDs. Choose another recent exchange from the selector.
3. Switch to Chennai to inspect the destination record. Choose **Customer portal · MAIN** for the gateway. Match correlation and side-specific IDs. Choose Hyderabad to show its separate worker and database. **Security Operations** lists the database the selected pool can connect to.
4. Repeat with **negative**, **invalid key**, **outside scope**, **duplicate replay** and **Simulated offline**. An authorized negative proves the query was permitted but the requested fact was false. An absent destination proof means no successful destination confirmation.
5. Use **Recovery → Hold broker delivery** for a safe classroom pause, then publish. For real outage evidence use the [integration report](PHASE_11_TEST_EVIDENCE.md). Running `--outage` interrupts shared local services.

Use **Export Unity replay** to save the current run. [Unity setup](../UNITY_SETUP.md) explains the read-only recording. When a result differs from expectations, inspect the receipt, state and health time. Avoid substituting the expected outcome for the observed one.
