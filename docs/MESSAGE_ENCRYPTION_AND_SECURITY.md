# What the broker can see

The sender uses the Python `cryptography` library to encrypt an event with AES-256-GCM and sign the envelope with Ed25519. The group key protects the event body. The signature proves possession of the corresponding sender key. The recipient also checks that the signer may send this event to this group and that the effect belongs to a committed request.

```mermaid
flowchart TD
    A[Typed service enum or empty payload] --> B[Canonical event document]
    C[Header and fresh 96-bit nonce] --> D[AES-256-GCM with header as AAD]
    B --> D
    D --> E[Ed25519 signature over header and ciphertext including tag]
    E --> F[Outbox and RabbitMQ over TLS]
    F --> G{Pinned signer and valid signature?}
    G -->|Yes| H{Valid tag and event policy?}
    H -->|Yes| I{Committed delivery, owner, version and stage?}
    I -->|Yes| J[Apply one business effect]
    G -->|No| K[Reject]
    H -->|No| K
    I -->|No| K
```

## Wire format

| Visible to the broker | Protected inside the ciphertext |
|---|---|
| Vhost, client identity, exchange, group routing key, queue, size, traffic timing and delivery properties | Request and correlation ID, causal ID, message ID, version, event type and event timestamp |
| Schema, pool, signer, subscriber, key generation ID, 12-byte nonce in hex | Reason code, exact permitted service enum or an empty object, destination and copies of sender and subscriber |
| Base64 ciphertext with a final 16-byte GCM tag, hex Ed25519 signature | No submitted form, address, password, account number, free-text note or bearer token |

Canonicalization is sorted-key compact ASCII JSON with non-finite numbers disabled. Header bytes are additional authenticated data. Signed bytes include the header and encoded ciphertext. The receiver caps the envelope size, checks canonical encoding, rejects unexpected fields, verifies the signature against `signing_public`, opens the ciphertext, validates the closed event policy, then verifies the committed digest, stage and owner. Wrong, unknown, malformed, nested or unauthorized values cannot be used to trigger service. Tampering usually fails signature validation before GCM is attempted. The isolated wrong-key preset deliberately signs ciphertext made with an unrelated AES key and fails at the tag check.

Retries, dead letters and replay retain the same sealed bytes. Subscriber copies are sealed separately. The broker namespace, group and signer can reveal the likely role. Outbox columns and telemetry include searchable **sanitized** event metadata. The entire database is not encrypted.

## Key boundaries

- Each live pool has independent random 32-byte keys per recipient group and Ed25519 seeds per identity. One trusted pool process hosts its logical roles. Its keyring spans the groups it serves. The portal has submission and staff-review identities and the corresponding encryption keys. The worker has no staff-review signing key. A dispatcher has no agent signing or encryption key.
- The migration owner pins the public verification keys by generation and signer. Ordinary pool roles cannot replace them. A compromised pool worker could act for its local worker identities. The host, database owner and migration job are privileged. This design does **not** provide end-to-end secrecy between individuals sharing a process.
- Each AES message nonce combines 4 random bytes with 8 bytes from a noncycling PostgreSQL sequence. Rollbacks cannot reuse a sequence value. Never reset or fork a database under the same active keys. After restoring or cloning data, generate new message keys before creating events.
- `DATA_ENCRYPTION_KEY` protects selected fields and pending federation intents. It is separate from the broker, JWT and HMAC keys. Existing readable legacy data is preserved. Field encryption does not protect every column or the original synthetic identity registry.

## Rotate in a maintenance window

Back up the private configuration and databases together. Stop the local project, then run these commands from its root.

```bash
docker compose stop
python3 scripts/setup_local.py --rotate
docker compose up -d --build --force-recreate
```

This adds new message keys and signing identities, retains historical decryption keys and pins both generations. The host bootstrap also retains historical seeds under the private host directory. Rotation is not key revocation or database re-encryption. A compromised key needs an incident-specific revocation and recovery process. Use `--renew` for leaf certificates instead. Never send private configuration with a replay or ZIP.

[Security and operational limits](../SECURITY.md) · [Lab procedure](ACADEMIC_DEMONSTRATION_GUIDE.md#inspect-an-encrypted-message)
