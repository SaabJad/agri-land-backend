"""Add assistant sessions and messages

Revision ID: 4a1c2d3e5f67
Revises: 2f8c9b4d6a11
Create Date: 2026-06-05 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "4a1c2d3e5f67"
down_revision: Union[str, None] = "2f8c9b4d6a11"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


assistant_session_status = postgresql.ENUM(
    "ACTIVE",
    "CLOSED",
    name="assistantsessionstatus",
    create_type=False,
)
assistant_message_role = postgresql.ENUM(
    "USER",
    "ASSISTANT",
    "SYSTEM",
    "TOOL",
    name="assistantmessagerole",
    create_type=False,
)


def upgrade() -> None:
    assistant_session_status.create(op.get_bind(), checkfirst=True)
    assistant_message_role.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "assistant_sessions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=True),
        sa.Column("status", assistant_session_status, nullable=False),
        sa.Column("metadata_json", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_assistant_sessions_id"), "assistant_sessions", ["id"], unique=False)

    op.create_table(
        "assistant_messages",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("session_id", sa.Integer(), nullable=False),
        sa.Column("role", assistant_message_role, nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("language", sa.String(length=50), nullable=True),
        sa.Column("intent", sa.String(length=100), nullable=True),
        sa.Column("context_snapshot_json", sa.JSON(), nullable=True),
        sa.Column("tool_calls_json", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["session_id"], ["assistant_sessions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_assistant_messages_id"), "assistant_messages", ["id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_assistant_messages_id"), table_name="assistant_messages")
    op.drop_table("assistant_messages")
    op.drop_index(op.f("ix_assistant_sessions_id"), table_name="assistant_sessions")
    op.drop_table("assistant_sessions")
    assistant_message_role.drop(op.get_bind(), checkfirst=True)
    assistant_session_status.drop(op.get_bind(), checkfirst=True)
