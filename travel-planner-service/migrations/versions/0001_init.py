"""init itinerary tables

Revision ID: 0001_init
Revises:
Create Date: 2025-10-20 00:00:00

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "0001_init"
down_revision = None
branch_labels = None
depends_on = None

SCHEMA = "planner"

def upgrade():
    op.execute(sa.text(f'CREATE SCHEMA IF NOT EXISTS "{SCHEMA}"'))

    op.create_table(
        "itineraries",
        sa.Column("id", sa.Text, primary_key=True),
        sa.Column("user_id", sa.Text, nullable=False),
        sa.Column("city", sa.Text, nullable=False),
        sa.Column("params", sa.JSON, nullable=False, server_default=sa.text("'{}'::json")),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        schema=SCHEMA,
    )

    op.create_table(
        "itinerary_items",
        sa.Column("id", sa.Text, primary_key=True),
        sa.Column("itinerary_id", sa.Text, nullable=False),
        sa.Column("day", sa.Integer, nullable=False),
        sa.Column("kind", sa.Text, nullable=False),
        sa.Column("payload", sa.JSON, nullable=False, server_default=sa.text("'{}'::json")),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["itinerary_id"], [f'{SCHEMA}.itineraries.id'], ondelete="CASCADE"),
        schema=SCHEMA,
    )

def downgrade():
    op.drop_table("itinerary_items", schema=SCHEMA)
    op.drop_table("itineraries", schema=SCHEMA)
