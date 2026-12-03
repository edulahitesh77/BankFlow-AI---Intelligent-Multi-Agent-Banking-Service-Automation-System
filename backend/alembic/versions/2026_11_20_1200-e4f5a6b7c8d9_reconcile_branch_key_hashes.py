"""Replace only historic built-in branch key hashes with configured local keys.

Revision ID: e4f5a6b7c8d9
Revises: c3d4e5f6a7b8
"""

import hashlib
from alembic import op
import sqlalchemy as sa
from app.config import settings

revision = "e4f5a6b7c8d9"
down_revision = "c3d4e5f6a7b8"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "revoked_tokens",
        sa.Column("jti", sa.String(length=36), primary_key=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_revoked_tokens_expires_at", "revoked_tokens", ["expires_at"])
    connection = op.get_bind()
    for branch_id, old_key, configured_key in (
        ("BLR001", "blr_fed_key_2026_secret", settings.BLR_BRANCH_SECRET),
        ("CHE001", "che_fed_key_2026_secret", settings.CHE_BRANCH_SECRET),
        ("HYD001", "hyd_fed_key_2026_secret", settings.HYD_BRANCH_SECRET),
    ):
        old_hash = hashlib.sha256(old_key.encode()).hexdigest()
        new_hash = hashlib.sha256(configured_key.encode()).hexdigest()
        connection.execute(
            sa.text("UPDATE branches SET api_key_hash=:new_hash WHERE branch_id=:branch_id AND api_key_hash=:old_hash"),
            {"new_hash": new_hash, "branch_id": branch_id, "old_hash": old_hash},
        )


def downgrade() -> None:
    # Reverting configured branch secrets to public defaults would be unsafe.
    op.drop_index("ix_revoked_tokens_expires_at", "revoked_tokens")
    op.drop_table("revoked_tokens")
