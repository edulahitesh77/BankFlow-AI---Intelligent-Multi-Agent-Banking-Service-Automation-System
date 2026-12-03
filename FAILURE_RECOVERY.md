# Failure handling and recovery

```mermaid
flowchart TD
    A[Delivery] --> B{Authentication and version valid?}
    B -->|No| C[Record permanent rejection]
    B -->|Yes| D{Stage committed?}
    D -->|Yes| E[ACK after commit]
    D -->|Transient error| F[Roll back stage and schedule same ciphertext]
    F --> G{Budget left?}
    G -->|Yes| A
    G -->|No| H[Encrypted dead letter and staff escalation]
    I[Owner failed or timed out] --> J[Release ownership and increment version]
    J --> K{Prior approval or recovery limit?}
    K -->|Yes| L[Human review]
    K -->|No| M[Assign a different eligible worker]
```

- The dispatcher waits for mandatory routing and confirmation. Connection errors open its circuit and delay reconnects by 2–15 seconds. A successful connection resets the delay. The UI gives the timestamp of the last report.
- A worker writes queue depth, consumer count and local health reports about every 5 seconds. Worker reports older than 20 seconds are considered stale. Signed heartbeat messages rotate among eligible identities. A heartbeat records that the shared process is running.
- A failed owner, a heartbeat older than 45 seconds or an unchanged active assignment older than 90 seconds triggers recovery. In one transaction, the supervisor locks the request, releases ownership, increments its version and requests a different owner. Approval on a previous version or more than three recoveries requires staff. Old versions cannot advance the request.
- Ordinary transient processing failures use three retries after 1, 2 and 4 seconds. Unavailable capacity has a separate budget of 30 retries with a delay starting at 250 ms and capped at 8 seconds. The failed stage rolls back to a savepoint. The new due date or dead-letter action commits before ACK. Database failure before commit causes requeue.
- Exhaustion records `DEAD_LETTER` and an escalation. The UI counter includes the last failed attempt, so three retries can show four failures. A supervisor or administrator can replay a confirmed transient dead letter for the current version in teaching mode. The original envelope, message ID and evidence survive. `live.dead` retains the encrypted copy. Permanent rejections and old plaintext messages cannot be replayed.

In **Recovery**, the controls inject a fault in one synthetic run. **Hold broker delivery** delays publication until **Publish to RabbitMQ**. **Stop assigned worker** marks one logical request owner failed. **Refuse branch query** makes the destination return a signed refusal. `python3 scripts/phase11_check.py --outage` separately exercises actual container stops. The watchdog runs within each worker process and resumes after restart. A complete pool outage suspends its work and reports until it restarts.

[Agent protocol](docs/AGENT_COMMUNICATION_PROTOCOL.md) · [Observed tests](docs/PHASE_11_TEST_EVIDENCE.md)
