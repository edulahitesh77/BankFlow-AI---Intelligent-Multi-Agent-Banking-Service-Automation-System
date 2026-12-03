# Three branches and one trusted gateway

Each branch has an HTTPS agent service on private port 8443, a worker and dispatcher, a private RabbitMQ vhost, PostgreSQL login, controller token and branch HMAC secret. The gateway is an internal FastAPI endpoint in the portal service. It holds the branch HMAC and controller credentials but can log into only the portal database. The branches cannot log into one another's databases. The migration owner initializes all databases and exits.

| Pool | PostgreSQL database | Broker vhost | Confirmation service |
|---|---|---|---|
| MAIN | `bankflow_ai` | `main` | Gateway on `backend` |
| Bengaluru | `bankflow_ai_blr` | `blr001` | `blr001` |
| Chennai | `bankflow_ai_che` | `che001` | `che001` |
| Hyderabad | `bankflow_ai_hyd` | `hyd001` | `hyd001` |

## A successful exchange

```mermaid
sequenceDiagram
    participant B as Bengaluru
    participant G as Gateway
    participant C as Chennai
    B->>B: Persist encrypted outbound intent and pending audit
    B->>G: HTTPS submit with source MAC
    G->>G: Check MAC, time, scope, registry and unique nonce
    G->>C: HTTPS confirm with destination MAC
    C->>C: Validate and claim nonce before private SQL
    C-->>G: Signed confirmation and destination audit ID
    G->>G: Verify result and commit gateway receipt
    G-->>B: Signed result bound to original request
    B->>B: Verify response and commit source audit
```

A live request must pass both local and remote prerequisites. Service revalidates them, which can generate a second exchange with the same correlation ID and a fresh nonce. Only the triple `AUTHORIZED`, `SUCCESS` and `confirmed=true` permits further processing.

| Permitted scope | Exact body keys | Conditions |
|---|---|---|
| `ACCOUNT_STATUS_CONFIRMATION` | `subject, account` | Active subject, account in this branch, same customer owns it, active account |
| `CUSTOMER_KYC_VERIFICATION` | `subject` | Active linked subject with explicit `kyc_ok` |
| `SERVICE_ELIGIBILITY_CONFIRMATION` | `subject, account, service` | All account and KYC checks plus service in the customer's explicit eligibility list |

The shared subject is a fictional link between branch-local identities. `CLASSROOM-A` has explicit KYC and eligibility. `CLASSROOM-B` is a negative fixture. Records without an explicit link or KYC must never acquire it through inference. The result contains a boolean and exchange evidence. No customer file, address, balance or account data returns to the source.

## Authentication and replay

`federation/security.py` sorts keys and uses compact ASCII JSON. The signed binding includes source, destination, scope, request and correlation IDs, integer Unix timestamp, random 32-hex nonce and SHA-256 digest of the canonical query. HMAC-SHA256 signs the canonical array `["bf-fed-1", purpose, binding]`. Response MACs bind both the original binding and sanitized result. Separate purpose strings distinguish submission, forwarding, response and recovery. Verification compares MACs in constant time.

Every endpoint requires the matching proof. The public exchange route additionally requires staff and a matching source branch. An unsigned call cannot borrow gateway credentials. Demo buttons invoke separate authenticated controls which build fixed fixtures inside the selected source branch. Source and destination verify certificates and hostnames when making HTTPS requests. The gateway reads the query to enforce policy. HMAC provides integrity and TLS provides confidentiality on each hop. No end-to-end confidentiality from the gateway is claimed.

## Partial failure

New queries must fall within ±90 seconds. Source, gateway and destination journals have a PostgreSQL primary key on `(side, source, nonce)`. The gateway commits the nonce before calling the destination. Concurrent users of a nonce cannot initiate a second destination lookup. Unknown or disabled branches, invalid proofs, unapproved scopes, stale requests and replay are refused. Authentication failure stops the exchange before the destination. An absent destination audit in that case is expected.

These are separate commits. A lost reply or offline endpoint leaves an encrypted pending source intent. The worker periodically revisits up to three pending intents older than 20 seconds. It sends a distinctly signed recovery request. A matching digest can retrieve a committed receipt, even after the original time window. If the destination never processed the query, it records `INTERRUPTED` without reading private customer data. Reconciliation appends evidence. It cannot reverse a failed verification or complete a service. Recovery depends on services returning and the source worker running. Disabled identities, lost keys or persistent data loss may require operator intervention.

Compare the three audit IDs and correlation in **Federation**. Use the results in [test evidence](PHASE_11_TEST_EVIDENCE.md) to distinguish simulated refusals from a real service interruption.
