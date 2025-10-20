from alembic import op
import sqlalchemy as sa

revision = "0001_init"
down_revision = None
branch_labels = None
depends_on = None
SCHEMA = "transport"

def upgrade():
    op.execute(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA}")
    op.create_table(
        "day_routes",
        sa.Column("id", sa.Text, primary_key=True),
        sa.Column("user_id", sa.Text, nullable=False),
        sa.Column("city", sa.Text, nullable=True),
        sa.Column("day", sa.Integer, nullable=False),
        sa.Column("mode", sa.Text, nullable=False),
        sa.Column("totals", sa.JSON, server_default=sa.text("'{}'::jsonb")),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), server_default=sa.text("now()")),
        schema=SCHEMA,
    )
    op.create_table(
        "legs",
        sa.Column("id", sa.Text, primary_key=True),
        sa.Column("route_id", sa.Text, nullable=False),
        sa.Column("frm", sa.Text, nullable=False),
        sa.Column("to", sa.Text, nullable=False),
        sa.Column("mode", sa.Text, nullable=False),
        sa.Column("distance_m", sa.Integer, nullable=False),
        sa.Column("duration_sec", sa.Integer, nullable=False),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), server_default=sa.text("now()")),
        schema=SCHEMA,
    )

def downgrade():
    op.drop_table("legs", schema=SCHEMA)
    op.drop_table("day_routes", schema=SCHEMA)
