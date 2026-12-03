"""expand_totp_secret_field

Revision ID: 09f71a2e4ca7
Revises: e510fef0e8e9
"""

from alembic import op
import sqlalchemy as sa


revision = "09f71a2e4ca7"
down_revision = "e510fef0e8e9"
branch_labels = None
depends_on = None


def upgrade():
    # Expand TOTPSecret.secret from String(64) to String(255) to accommodate Fernet ciphertext
    # Use batch operations for SQLite compatibility
    with op.batch_alter_table("totp_secrets") as batch_op:
        batch_op.alter_column("secret", type_=sa.String(255), existing_type=sa.String(64))


def downgrade():
    # Downgrade is not safe for production data - Fernet ciphertext may exceed 64 chars
    # This is a one-way migration for production safety
    raise RuntimeError("Downgrade not supported: TOTP secret field expansion is irreversible")
