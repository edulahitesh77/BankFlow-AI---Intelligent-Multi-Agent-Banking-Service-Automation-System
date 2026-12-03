"""Pin signing keys in an owner-managed registry and retain per-delivery rule traces."""

from alembic import op

revision = "phase11_evidence"
down_revision = "phase11"


def upgrade():
    op.execute("""
      CREATE TABLE signing_public(kid text, signer text, public_key bytea NOT NULL, PRIMARY KEY(kid,signer));
      ALTER TABLE outbox ADD rules jsonb, ADD first_published timestamptz;
      UPDATE outbox SET first_published=published WHERE NOT dlq;
    """)


def downgrade():
    raise RuntimeError("Restore a consistent backup to preserve signing history.")
