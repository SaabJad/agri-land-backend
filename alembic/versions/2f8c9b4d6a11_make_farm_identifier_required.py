"""Make farm_identifier required

Revision ID: 2f8c9b4d6a11
Revises: b80a3d3aad73
Create Date: 2026-06-05 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "2f8c9b4d6a11"
down_revision: Union[str, None] = "b80a3d3aad73"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        UPDATE farms
        SET farm_identifier = 'FARM-' || id::text
        WHERE farm_identifier IS NULL OR btrim(farm_identifier) = ''
        """
    )
    op.alter_column(
        "farms",
        "farm_identifier",
        existing_type=sa.String(length=255),
        nullable=False,
    )


def downgrade() -> None:
    op.alter_column(
        "farms",
        "farm_identifier",
        existing_type=sa.String(length=255),
        nullable=True,
    )
