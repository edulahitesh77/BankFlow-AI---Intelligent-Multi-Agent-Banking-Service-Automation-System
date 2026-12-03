"""Isolate execution modes, encrypt deliveries and record federation receipts."""

from alembic import op

revision = "phase11"
down_revision = "e4f5a6b7c8d9"


def upgrade():
    op.execute("""
    ALTER TABLE requests ADD execution_mode text NOT NULL DEFAULT 'LEGACY',
        ADD run_id text, ADD approved_version integer, ADD experiment text;
    ALTER TABLE customers ADD identity_ref text UNIQUE, ADD kyc_ok boolean NOT NULL DEFAULT false,
        ADD eligible jsonb NOT NULL DEFAULT '[]';
    CREATE SEQUENCE message_nonce AS bigint NO CYCLE;
    CREATE TABLE outbox (
        id bigserial PRIMARY KEY, message_id text NOT NULL, recipient text NOT NULL,
        request_id text NOT NULL, version integer NOT NULL, sender text NOT NULL,
        event text NOT NULL, cause text, reason text, envelope jsonb NOT NULL, digest text NOT NULL,
        created timestamptz NOT NULL DEFAULT clock_timestamp(), due timestamptz NOT NULL DEFAULT now(),
        published timestamptz, processed timestamptz, ack_sent timestamptz,
        status text NOT NULL DEFAULT 'PENDING', result text, actor text,
        retries integer NOT NULL DEFAULT 0, duplicates integer NOT NULL DEFAULT 0,
        dlq boolean NOT NULL DEFAULT false, encrypt_us float, decrypt_us float, tls text,
        UNIQUE(message_id,recipient), UNIQUE(digest)
    );
    CREATE INDEX pending_delivery ON outbox(due,id) WHERE published IS NULL;
    CREATE INDEX trace_delivery ON outbox(request_id,id);
    CREATE TABLE receipts (
        id bigserial PRIMARY KEY, delivery bigint REFERENCES outbox, digest text NOT NULL,
        recipient text NOT NULL, outcome text NOT NULL, at timestamptz NOT NULL DEFAULT clock_timestamp()
    );
    CREATE TABLE federation_journal (
        side text NOT NULL, source text NOT NULL, nonce text NOT NULL,
        correlation text NOT NULL, digest text NOT NULL, sealed text, receipt jsonb,
        started timestamptz NOT NULL DEFAULT clock_timestamp(),
        PRIMARY KEY(side,source,nonce)
    );
    CREATE TABLE runtime_state (name text PRIMARY KEY, value jsonb NOT NULL,
        updated timestamptz NOT NULL DEFAULT clock_timestamp());
    """)


def downgrade():
    raise RuntimeError(
        "Preserve security receipts and nonce history. Restore a consistent backup instead."
    )
