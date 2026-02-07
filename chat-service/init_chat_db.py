"""
Chat Service Database Initialization Script

This script initializes the PostgreSQL database for LangGraph checkpointer.
It creates the necessary tables for storing conversation checkpoints.

Usage:
    python init_chat_db.py

Requirements:
    - PostgreSQL database created
    - CHAT_POSTGRES_URI set in .env file
"""

import os
import asyncio
import logging
from pathlib import Path
from dotenv import load_dotenv

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("chat-db-init")

# Load environment variables
env_path = Path(__file__).parent / '.env'
load_dotenv(dotenv_path=env_path)

# Get database URI
POSTGRES_URI = os.getenv(
    "CHAT_POSTGRES_URI",
    "postgresql://postgres:postgres@localhost:5432/travel_agent_chat"
)

async def init_database():
    """Initialize the chat service database with required tables."""
    try:
        logger.info("=" * 70)
        logger.info("🔧 Chat Service Database Initialization")
        logger.info("=" * 70)
        
        # Import the checkpointer
        from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
        
        # Parse connection string for display (hide password)
        display_uri = POSTGRES_URI.split('@')[-1] if '@' in POSTGRES_URI else POSTGRES_URI
        logger.info(f"📍 Database: {display_uri}")
        
        # Create checkpointer instance
        logger.info("🔌 Connecting to PostgreSQL...")
        checkpointer = AsyncPostgresSaver.from_conn_string(POSTGRES_URI)
        
        # Setup tables (creates if not exist)
        logger.info("📊 Creating checkpoint tables...")
        await checkpointer.setup()
        
        logger.info("✅ Checkpoint tables created successfully!")
        logger.info("")
        logger.info("📋 Tables created:")
        logger.info("   • checkpoints - Stores conversation states")
        logger.info("   • checkpoint_writes - Stores checkpoint transactions")
        logger.info("")
        
        # Close connection
        await checkpointer.aclose()
        logger.info("✅ Database initialization complete!")
        logger.info("=" * 70)
        
        return True
        
    except ImportError as e:
        logger.error("❌ Import Error: langgraph-checkpoint-postgres not installed")
        logger.error("   Run: pip install langgraph-checkpoint-postgres>=2.0.0")
        logger.error(f"   Error: {e}")
        return False
        
    except Exception as e:
        logger.error("=" * 70)
        logger.error("❌ Database initialization failed!")
        logger.error(f"Error: {e}")
        logger.error("")
        logger.error("Common issues:")
        logger.error("1. PostgreSQL not running")
        logger.error("   → Start PostgreSQL: docker-compose up -d postgres")
        logger.error("")
        logger.error("2. Database not created")
        logger.error("   → Create DB: psql -U postgres -c 'CREATE DATABASE travel_agent_chat;'")
        logger.error("")
        logger.error("3. Wrong connection string in .env")
        logger.error(f"   → Current: {display_uri}")
        logger.error("   → Format: postgresql://user:password@host:port/database")
        logger.error("")
        logger.error("4. Firewall blocking connection")
        logger.error("   → Check PostgreSQL is accessible on the specified port")
        logger.error("=" * 70)
        return False

async def verify_tables():
    """Verify that tables were created successfully."""
    try:
        import asyncpg
        
        # Parse connection string
        from urllib.parse import urlparse
        parsed = urlparse(POSTGRES_URI)
        
        # Connect to database
        conn = await asyncpg.connect(
            host=parsed.hostname,
            port=parsed.port or 5432,
            user=parsed.username,
            password=parsed.password,
            database=parsed.path.lstrip('/')
        )
        
        # Check for tables
        tables = await conn.fetch("""
            SELECT table_name 
            FROM information_schema.tables 
            WHERE table_schema = 'public' 
            AND table_name IN ('checkpoints', 'checkpoint_writes')
        """)
        
        await conn.close()
        
        if len(tables) == 2:
            logger.info("✅ Verification: Both tables exist")
            return True
        else:
            logger.warning(f"⚠️  Verification: Only {len(tables)} table(s) found")
            return False
            
    except Exception as e:
        logger.warning(f"⚠️  Could not verify tables: {e}")
        return None

async def show_table_info():
    """Show information about the created tables."""
    try:
        import asyncpg
        from urllib.parse import urlparse
        
        parsed = urlparse(POSTGRES_URI)
        conn = await asyncpg.connect(
            host=parsed.hostname,
            port=parsed.port or 5432,
            user=parsed.username,
            password=parsed.password,
            database=parsed.path.lstrip('/')
        )
        
        logger.info("")
        logger.info("📊 Table Structure:")
        logger.info("")
        
        # Get checkpoints table info
        columns = await conn.fetch("""
            SELECT column_name, data_type 
            FROM information_schema.columns 
            WHERE table_name = 'checkpoints'
            ORDER BY ordinal_position
        """)
        
        logger.info("   checkpoints table:")
        for col in columns:
            logger.info(f"      • {col['column_name']}: {col['data_type']}")
        
        logger.info("")
        
        # Get checkpoint_writes table info
        columns = await conn.fetch("""
            SELECT column_name, data_type 
            FROM information_schema.columns 
            WHERE table_name = 'checkpoint_writes'
            ORDER BY ordinal_position
        """)
        
        logger.info("   checkpoint_writes table:")
        for col in columns:
            logger.info(f"      • {col['column_name']}: {col['data_type']}")
        
        await conn.close()
        
    except Exception as e:
        logger.debug(f"Could not show table info: {e}")

def main():
    """Main entry point."""
    logger.info("")
    logger.info("Starting chat service database initialization...")
    logger.info("")
    
    # Check if asyncpg is installed
    try:
        import asyncpg
    except ImportError:
        logger.warning("⚠️  asyncpg not installed (optional for verification)")
        logger.warning("   Run: pip install asyncpg")
        logger.info("")
    
    # Run initialization
    success = asyncio.run(init_database())
    
    if success:
        # Verify tables
        asyncio.run(verify_tables())
        
        # Show table structure
        asyncio.run(show_table_info())
        
        logger.info("")
        logger.info("=" * 70)
        logger.info("🎉 SUCCESS! Chat service database is ready!")
        logger.info("=" * 70)
        logger.info("")
        logger.info("Next steps:")
        logger.info("1. Update main.py to use the checkpointer")
        logger.info("2. Restart chat service: docker-compose restart chat-service")
        logger.info("3. Test: curl http://localhost:8006/health")
        logger.info("")
        return 0
    else:
        logger.error("")
        logger.error("❌ Database initialization failed. Please fix the errors above.")
        logger.error("")
        return 1

if __name__ == "__main__":
    exit(main())
