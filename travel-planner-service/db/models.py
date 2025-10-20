from alembic import op
import sqlalchemy as sa

# Revision identifiers, used by Alembic.
revision = "0001_init"
down_revision = None
branch_labels = None
depends_on = None

SCHEMA = "planner"

def upgrade():
    # Ensure schema exists
    op.execute(f'CREATE SCHEMA IF NOT EXISTS "{SCHEMA}"')

    # itineraries
    op.create_table(
        "itineraries",
        sa.Column("id", sa.Text, primary_key=True),
        sa.Column("user_id", sa.Text, nullable=False),
        sa.Column("city", sa.Text, nullable=False),
        sa.Column("params", sa.JSON, server_default=sa.text("'{}'::json"), nullable=False),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), server_default=sa.text("now()")),
        schema=SCHEMA,
    )

    # itinerary_items
    op.create_table(
        "itinerary_items",
        sa.Column("id", sa.Text, primary_key=True),
        sa.Column("itinerary_id", sa.Text, nullable=False),
        sa.Column("day", sa.Integer, nullable=False),
        sa.Column("start_time", sa.Text, nullable=False),
        sa.Column("end_time", sa.Text, nullable=False),
        sa.Column("title", sa.Text, nullable=False),
        sa.Column("location", sa.Text, nullable=False),
        sa.Column("tags", sa.JSON, server_default=sa.text("'[]'::json"), nullable=False),
        sa.Column("meta", sa.JSON, server_default=sa.text("'{}'::json"), nullable=False),
        schema=SCHEMA,
    )

def downgrade():
    op.drop_table("itinerary_items", schema=SCHEMA)
    op.drop_table("itineraries", schema=SCHEMA)
