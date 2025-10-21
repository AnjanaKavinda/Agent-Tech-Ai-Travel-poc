from alembic import op

revision = "0001_init"
down_revision = None

def upgrade():
    op.execute("""
    CREATE TABLE IF NOT EXISTS itineraries (
      id BIGSERIAL PRIMARY KEY,
      user_id TEXT NOT NULL,
      city TEXT NOT NULL,
      request JSONB NOT NULL,
      created_at TIMESTAMPTZ NOT NULL DEFAULT now()
    );
    """)
    op.execute("""
    CREATE TABLE IF NOT EXISTS itinerary_items (
      id BIGSERIAL PRIMARY KEY,
      itinerary_id BIGINT NOT NULL REFERENCES itineraries(id) ON DELETE CASCADE,
      day INT NOT NULL,
      start_time TEXT NOT NULL,
      end_time TEXT NOT NULL,
      title TEXT NOT NULL,
      location TEXT NOT NULL,
      tags TEXT[] NOT NULL DEFAULT '{}',
      meta JSONB NOT NULL DEFAULT '{}'::jsonb
    );
    """)
    op.execute("CREATE INDEX IF NOT EXISTS idx_itinerary_items_itid_day ON itinerary_items(itinerary_id, day);")

def downgrade():
    op.execute("DROP TABLE IF EXISTS itinerary_items;")
    op.execute("DROP TABLE IF EXISTS itineraries;")
