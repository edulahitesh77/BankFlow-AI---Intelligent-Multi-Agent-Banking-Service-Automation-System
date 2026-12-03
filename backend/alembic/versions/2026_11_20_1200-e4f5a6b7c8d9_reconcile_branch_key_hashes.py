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
    for branch_id, old_hash, configured_key in (
        ("BLR001", "099a6747dcdf18e86595a191eb1a3c7d2c4d7bebe81f7f754ac7350a64c25c6c", settings.BLR_BRANCH_SECRET),
        ("CHE001", "6bcbad525774eeebea98c08c7bcf269614ac3626536d8b44e66f10d45608c1b8", settings.CHE_BRANCH_SECRET),
        ("HYD001", "f1597e0e700f09c21f27a29126e7db2cdd313869dd835fc4a60ab430dba8a720", settings.HYD_BRANCH_SECRET),
    ):
        new_hash = hashlib.sha256(configured_key.encode()).hexdigest()
        connection.execute(
            sa.text("UPDATE branches SET api_key_hash=:new_hash WHERE branch_id=:branch_id AND api_key_hash=:old_hash"),
            {"new_hash": new_hash, "branch_id": branch_id, "old_hash": old_hash},
        )


def downgrade() -> None:
    # Reverting configured branch secrets to public defaults would be unsafe.
    op.drop_index("ix_revoked_tokens_expires_at", "revoked_tokens")
    op.drop_table("revoked_tokens")
