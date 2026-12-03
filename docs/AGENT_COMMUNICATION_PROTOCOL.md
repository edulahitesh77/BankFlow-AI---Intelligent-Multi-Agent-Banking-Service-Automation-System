# Agent communication protocol

## One delivery drives one stage

```mermaid
sequenceDiagram
    participant C as Customer
    participant D as Local PostgreSQL
    participant P as Dispatcher
    participant Q as RabbitMQ
    participant I as Intake
    participant R as Request
    participant V as Verification
    participant S as Specialist
    participant H as Supervisor
    C->>D: NEW and encrypted REQUEST_CREATED
    P->>D: Lock due committed row
    P->>Q: Persistent publish with mandatory routing
    Q-->>P: Publisher confirm
    P->>D: Record delivery
    Q->>I: Open and classify
    I->>D: Commit decision, receipt and next outbox row
    I-->>Q: Manual ACK
    Note over D,Q: Each subsequent arrow repeats the same outbox and receipt protocol
    Q->>R: REQUEST_CLASSIFIED
    Q->>H: REQUEST_ASSIGNED
    Q->>V: REQUEST_ACCEPTED
    Q->>S: VERIFICATION_COMPLETED
    Q->>H: SERVICE_STARTED and SERVICE_COMPLETED
    Q->>C: SERVICE_COMPLETED
```

`live.protocol.RULES` is the closed policy. Classifications and staff approval target `assignment`. Corrections target `customer`. Referral, failed verification and service outcomes can have independent customer and supervisor subscribers. Heartbeats and owner failures go to `supervisor`. A service-group callback selects the matching specialist. The source and destination of broker messages must both equal the local pool. Federation uses a different, signed HTTPS protocol.

## Contract

The encrypted document contains schema `bf1`, pool and destination, UUID message ID, request ID, correlation ID, causal message ID when present, integer assignment version, timestamp with timezone, sender, subscriber group, event, reason code and payload. Correlation equals the request code throughout corrections, assignment, federation and recovery. Heartbeats use the sentinel `HEARTBEAT`. Payload is exactly the approved service enum or an empty object. See [wire protection](MESSAGE_ENCRYPTION_AND_SECURITY.md).

## Delivery guarantees

1. Under the same PostgreSQL transaction, update the request, append the event and insert one encrypted outbox row per subscriber. Rollback removes all of these changes. The nonce sequence still advances.
2. A separate process locks due rows using `FOR UPDATE SKIP LOCKED`. It sends to the local durable `live` direct exchange. A routing key names the subscriber group, which binds to `live.<group>`. Messages are persistent. Mandatory routing and publisher confirms precede the delivered marker. A negative confirm, missing binding or broken TLS connection leaves the row pending.
3. A continuously running worker registers six `basic_consume` callbacks with prefetch 2 and auto-ack disabled. It locks the row by digest and subscriber, authenticates the bytes and verifies their match to the committed delivery. The request, version, stage and current owner must match. A database uniqueness constraint covers `(message_id, recipient)`. An owner is locked before assignment.
4. Commit the business effect, next messages, status and receipt together. Then send ACK. `ack_sent` is an observation at the client. RabbitMQ does not confirm an ACK to the consumer. A crash between ACK and telemetry can leave that timestamp absent.
5. If a publisher crashes after confirmation but before commit, the pending row can publish again. A consumer racing that rollback cannot apply an undelivered row. A crash after business commit but before ACK causes redelivery. The committed inbox state suppresses repeated effects independently for each subscriber.

The transport is at least once. Idempotency protects the local effect. Delivery order across queues, atomic transactions across databases and exactly-once transport are not promised. The supervisor reads persisted assignments and queue observations after restart. SIGTERM stops new work and closes the AMQP connection. Shutdown or connection loss can cause redelivery.

## Reading the trace

`first_published` is the first confirmed publish. `published` is the last confirmation, which can be the dead-letter copy. `processed` records the handler outcome. Latency spans outbox creation to processing and can include deliberate holds and retries. `rules` describes checks the handler actually reached. `receipts` records individual outcomes, including duplicate suppression. Unknown bodies produce a digest and fixed reason only. The live trace shows up to 200 deliveries and 250 recent receipts. Select a lesson to narrow this window.

[Recovery and authorized replay](../FAILURE_RECOVERY.md) describes retry timing and version changes.
