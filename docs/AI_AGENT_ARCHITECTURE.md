# How BankFlow makes decisions

An agent knows a task, some rules and the actions it is allowed to take. Its environment includes requests, other agents, queue state, deadlines and human decisions. Perception means reading a validated event and current database state. An action changes that state and records the next event. Autonomy is bounded by the rules and supervisor permissions. There is no learning or language model in this loop.

```mermaid
flowchart LR
    UI[React portals] -->|Loopback HTTP and WS or optional TLS| Proxy[Nginx]
    Proxy -->|Verified HTTPS and WSS| API[FastAPI]
    U[Unity viewer] -->|read only| API
    API --> M[(Portal PostgreSQL)]
    subgraph Live["Live execution in each pool"]
        D[(Local requests and outbox)] --> P[Dispatcher]
        P -->|AMQPS| Q[RabbitMQ private vhost]
        Q --> W[Registered agent consumers]
        W --> D
    end
    API -->|customer submissions or branch controls| D
    W -->|remote verification| F[Trusted federation gateway]
    API --> S[Mesa tick runner]
    S -->|SIM rows only| M
```

The customer portal uses the MAIN pool. The three teaching branches each repeat the live execution block with a different database, agent registry, vhost and signing identities. The gateway runs with the portal API. It can contact private HTTPS branch services but has no database credentials for those branches.

## Agent field guide

| Role | What it sees | Rule and action | Where to see it |
|---|---|---|---|
| Customer | A synthetic form, corrections, notifications | Create a request, resubmit the amended version, receive its outcome | Lessons 1 and 3, customer portal |
| Intake | Service type, required fields and risk flags | Classify complete input. Return missing fields. Refer sensitive cases. Emit a reason. | Lessons 1, 3 and 10 |
| Request | Classified work, current bindings, worker health and workload | Select and lock one available owner. Accept this version and refer it for verification. | Lessons 2, 9 and 11 |
| Verification | Live customer, account, service prerequisites, review status and any remote proof | Require ownership, active status and all applicable confirmations. Reject uncertainty or refer for review. | Lessons 1 and 6 |
| Service | Verified request and matching skill | Recheck form, account, remote proof where applicable and approval. Perform simulated fulfillment once. | Lesson 1 and the four portal forms |
| Supervisor | Heartbeats, failed owners, queue reports, referrals and retries | Coordinate reassignment or escalation. Only a human can approve mandatory review. | Lessons 9 and 10, Recovery |

Request agents number 2–16 per live pool, configured by `REQUEST_AGENTS`. One available agent owns at most one active request. Default scheduling prefers an idle agent with fewer completed tasks, breaking ties by database ID. A specialist handles exactly one of `CHEQUE_BOOK`, `DEBIT_CARD_REPLACEMENT`, `ADDRESS_UPDATE` or `ACCOUNT_APPLICATION`. New account pre-screening has no existing-account prerequisite and always requires human review. There is no account opening or credit approval.

## Execution modes

- `LIVE` advances on authenticated broker deliveries. Each pool uses one consumer process with several logical agent instances. Requests overlap in the queues. A pool's callbacks execute serially, and pools run independently. The persisted assignment determines ownership.
- `SIM` advances on Mesa ticks. The model captures the stage IDs at the start of a tick and directly invokes the eligible roles. It writes simulation telemetry without publishing live work. The live registry uses the `L.` prefix to keep its assignments separate.
- `LEGACY` marks pre-upgrade records. They remain available for inspection. Old plaintext queues are excluded from the live pipeline. Eligible portal corrections or human approval start an explicit live continuation. Inspect other unfinished legacy requests individually.

The happy path is `NEW → CLASSIFIED → QUEUED → VERIFIED → IN_SERVICE → COMPLETED`. Exceptions include `NEEDS_CORRECTION`, `HUMAN_REVIEW`, `REJECTED_INPUT` and `FAILED`. An approval returns work to assignment for fresh verification. A change of version invalidates approval. Changing a lost-card reason to “damaged” cannot erase a previous referral.

## Implementation map

The six roles live in `backend/app/agents`. `simulation/model.py` and `simulation/state_machine.py` provide ticks and lifecycle checks. `live/pipeline.py` binds roles to PostgreSQL rows, handles deliveries and monitors stalled owners. `services/bank_service.py` and `services/request_service.py` handle staff and customer decisions. `live/evidence.py` and `live/unity.py` project the recorded state into read-only views.
