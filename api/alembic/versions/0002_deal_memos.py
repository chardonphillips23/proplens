"""Deal Scout memos.

Revision ID: 0002
Revises: 0001
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "deal_memos",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("saved_search_id", sa.Integer, sa.ForeignKey("saved_searches.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("trigger", sa.String(20), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("model", sa.String(100), nullable=False),
        sa.Column("summary", sa.Text, nullable=False),
        sa.Column("picks", postgresql.JSONB, nullable=False, server_default="[]"),
        sa.Column("steps", sa.Integer, nullable=False, server_default="0"),
        sa.Column("input_tokens", sa.Integer, nullable=False, server_default="0"),
        sa.Column("output_tokens", sa.Integer, nullable=False, server_default="0"),
        sa.CheckConstraint("status IN ('completed', 'failed')", name="ck_deal_memos_status"),
        sa.CheckConstraint("trigger IN ('schedule', 'manual')", name="ck_deal_memos_trigger"),
    )
    op.create_index("ix_deal_memos_user_id", "deal_memos", ["user_id"])
    op.create_index("ix_deal_memos_search_created", "deal_memos", ["saved_search_id", "created_at"])
    op.create_index("ix_deal_memos_created", "deal_memos", ["created_at"])


def downgrade() -> None:
    op.drop_table("deal_memos")
