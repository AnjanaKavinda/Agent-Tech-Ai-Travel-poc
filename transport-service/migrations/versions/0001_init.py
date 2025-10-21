from alembic import op

revision = "0001_init"
down_revision = None

def upgrade():
    op.execute("""
    CREATE TABLE IF NOT EXISTS day_routes (
      id BIGSERIAL PRIMARY KEY,
      user_id TEXT NOT NULL,
      city TEXT,
      day INT NOT NULL,
      mode TEXT NOT NULL,
      totals JSONB NOT NULL DEFAULT '{}'::jsonb,
      created_at TIMESTAMPTZ NOT NULL DEFAULT now()
    );
    """)
    op.execute("""
    CREATE TABLE IF NOT EXISTS route_legs (
      id BIGSERIAL PRIMARY KEY,
      route_id BIGINT NOT NULL REFERENCES day_routes(id) ON DELETE CASCADE,
      frm TEXT NOT NULL,
      to TEXT NOT NULL,
      mode TEXT NOT NULL,
      distance_m INT NOT NULL,
      duration_sec INT NOT NULL
    );
    """)
    op.execute("CREATE INDEX IF NOT EXISTS idx_route_legs_route ON route_legs(route_id);")

def downgrade():
    op.execute("DROP TABLE IF EXISTS route_legs;")
    op.execute("DROP TABLE IF EXISTS day_routes;")
