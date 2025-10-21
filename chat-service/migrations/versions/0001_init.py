from alembic import op

revision = "0001_init"
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    op.execute("""
    CREATE TABLE IF NOT EXISTS conversations (
      thread_id TEXT PRIMARY KEY,
      user_id   TEXT NOT NULL,
      created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
      updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
    );
    """)
    op.execute("""
    CREATE TABLE IF NOT EXISTS messages (
      id BIGSERIAL PRIMARY KEY,
      thread_id TEXT NOT NULL REFERENCES conversations(thread_id) ON DELETE CASCADE,
      role TEXT NOT NULL,
      content TEXT NOT NULL,
      meta JSONB NOT NULL DEFAULT '{}'::jsonb,
      created_at TIMESTAMPTZ NOT NULL DEFAULT now()
    );
    """)
    op.execute("CREATE INDEX IF NOT EXISTS idx_messages_thread_created ON messages(thread_id, created_at);")
    op.execute("""
    CREATE OR REPLACE FUNCTION bump_conversation_updated_at()
    RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
      UPDATE conversations SET updated_at = now() WHERE thread_id = NEW.thread_id;
      RETURN NEW;
    END $$;
    """)
    op.execute("""
    DO $$
    BEGIN
      IF NOT EXISTS (SELECT 1 FROM pg_trigger WHERE tgname='tr_bump_convo_updated_on_message') THEN
        CREATE TRIGGER tr_bump_convo_updated_on_message
        AFTER INSERT ON messages
        FOR EACH ROW EXECUTE FUNCTION bump_conversation_updated_at();
      END IF;
    END $$;
    """)

def downgrade():
    op.execute("DROP TRIGGER IF EXISTS tr_bump_convo_updated_on_message ON messages;")
    op.execute("DROP FUNCTION IF EXISTS bump_conversation_updated_at;")
    op.execute("DROP TABLE IF EXISTS messages;")
    op.execute("DROP TABLE IF EXISTS conversations;")
