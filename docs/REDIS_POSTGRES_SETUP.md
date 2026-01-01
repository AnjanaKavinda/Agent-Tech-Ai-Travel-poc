# Redis & PostgreSQL Configuration Guide

**Date:** December 26, 2025  
**Purpose:** Set up Redis and PostgreSQL for the Travel Agent AI services

---

## 🎯 Overview

This guide will help you set up:
1. **Redis** - For caching and performance optimization
2. **PostgreSQL** - For data persistence

Both can be run via Docker (recommended) or installed locally.

---

## 📋 Prerequisites

- Docker Desktop installed (recommended)
- OR Local Redis + PostgreSQL installations
- Python virtual environment activated

---

## 🐳 Option 1: Docker Setup (Recommended)

### Benefits
✅ Easy setup and teardown  
✅ Isolated from local system  
✅ Consistent across environments  
✅ Already configured in `docker-compose.yml`

### Quick Start

```bash
# Start Redis and PostgreSQL only
docker-compose up -d redis user-db

# Verify services are running
docker-compose ps

# Check logs
docker-compose logs redis
docker-compose logs user-db
```

### Service Details

**Redis:**
- Port: `6379`
- Host: `localhost` (or `redis` in Docker network)
- Connection URL: `redis://localhost:6379`
- Databases: Multiple databases (0-15)
  - DB 0: chat-service, travel-planner-service, transport-service, dining-service
  - DB 1: Available
  - DB 2: Available
  - etc.

**PostgreSQL:**
- Port: `5432`
- Host: `localhost` (or `user-db` in Docker network)
- Database: `travel`
- User: `app`
- Password: `app`
- Connection URL: `postgresql+asyncpg://app:app@localhost:5432/travel`

### Health Checks

```bash
# Check Redis
docker exec -it $(docker-compose ps -q redis) redis-cli ping
# Expected: PONG

# Check PostgreSQL
docker exec -it $(docker-compose ps -q user-db) psql -U app -d travel -c "SELECT 1;"
# Expected: 1 row returned
```

### Stop Services

```bash
# Stop services but keep data
docker-compose stop redis user-db

# Stop and remove services (keeps volumes)
docker-compose down

# Stop and remove everything including data (CAUTION!)
docker-compose down -v
```

---

## 💻 Option 2: Local Installation

### Install Redis (Windows)

**Method 1: Using WSL (Recommended)**
```bash
# In WSL Ubuntu
sudo apt update
sudo apt install redis-server

# Start Redis
sudo service redis-server start

# Test
redis-cli ping
```

**Method 2: Using Memurai (Windows Native)**
1. Download from: https://www.memurai.com/
2. Install and start service
3. Default port: 6379

### Install PostgreSQL (Windows)

**Download & Install:**
1. Download from: https://www.postgresql.org/download/windows/
2. Run installer (version 15 or higher recommended)
3. During installation:
   - Port: `5432`
   - Username: `postgres`
   - Set a password (remember it!)
   - Locale: Default

**Create Database & User:**
```sql
-- Open pgAdmin or psql
-- Connect to PostgreSQL

-- Create user
CREATE USER app WITH PASSWORD 'app';

-- Create database
CREATE DATABASE travel OWNER app;

-- Grant privileges
GRANT ALL PRIVILEGES ON DATABASE travel TO app;
```

**Test Connection:**
```bash
psql -U app -d travel -h localhost -p 5432
# Enter password: app
```

---

## 🔧 Configure Services

### 1. Update .env Files for Local Development

**For services running OUTSIDE Docker:**

#### chat-service/.env
```bash
# Use localhost for local Redis/DB
REDIS_URL=redis://localhost:6379/0
DATABASE_URL=postgresql+asyncpg://app:app@localhost:5432/travel
SQLALCHEMY_DATABASE_URL=postgresql+asyncpg://app:app@localhost:5432/travel
```

#### travel-planner-service/.env
```bash
REDIS_URL=redis://localhost:6379/1
DATABASE_URL=postgresql+asyncpg://app:app@localhost:5432/travel
SQLALCHEMY_DATABASE_URL=postgresql+asyncpg://app:app@localhost:5432/travel
```

#### transport-service/.env
```bash
REDIS_URL=redis://localhost:6379/2
DATABASE_URL=postgresql+asyncpg://app:app@localhost:5432/travel
SQLALCHEMY_DATABASE_URL=postgresql+asyncpg://app:app@localhost:5432/travel
```

#### dining-service/.env
```bash
REDIS_URL=redis://localhost:6379/4
```

#### user-service/.env
```bash
REDIS_URL=redis://localhost:6379/0
DATABASE_URL=postgresql+asyncpg://app:app@localhost:5432/travel
```

**For services running INSIDE Docker:**
Use `redis` and `user-db` as hostnames (already configured in docker-compose.yml)

---

## ✅ Verify Configuration

### Test Script

Create and run this test script:

```python
# test_redis_postgres.py
import asyncio
import asyncpg
from redis import asyncio as aioredis

async def test_redis():
    print("Testing Redis connection...")
    try:
        redis = await aioredis.from_url(
            "redis://localhost:6379",
            decode_responses=True
        )
        await redis.ping()
        await redis.set("test_key", "test_value", ex=10)
        value = await redis.get("test_key")
        await redis.close()
        
        if value == "test_value":
            print("✅ Redis connection successful!")
            return True
        else:
            print(f"❌ Redis value mismatch: {value}")
            return False
    except Exception as e:
        print(f"❌ Redis connection failed: {e}")
        return False

async def test_postgres():
    print("\nTesting PostgreSQL connection...")
    try:
        conn = await asyncpg.connect(
            "postgresql://app:app@localhost:5432/travel"
        )
        result = await conn.fetchval("SELECT 1")
        await conn.close()
        
        if result == 1:
            print("✅ PostgreSQL connection successful!")
            return True
        else:
            print(f"❌ PostgreSQL query failed: {result}")
            return False
    except Exception as e:
        print(f"❌ PostgreSQL connection failed: {e}")
        return False

async def main():
    print("=" * 60)
    print("REDIS & POSTGRESQL CONNECTION TEST")
    print("=" * 60)
    
    redis_ok = await test_redis()
    postgres_ok = await test_postgres()
    
    print("\n" + "=" * 60)
    print("RESULTS")
    print("=" * 60)
    print(f"Redis:      {'✅ OK' if redis_ok else '❌ FAIL'}")
    print(f"PostgreSQL: {'✅ OK' if postgres_ok else '❌ FAIL'}")
    print("=" * 60)
    
    if redis_ok and postgres_ok:
        print("\n🎉 All connections successful! Ready to proceed.")
    else:
        print("\n⚠️  Some connections failed. Check configuration.")

if __name__ == "__main__":
    asyncio.run(main())
```

Run the test:
```bash
python test_redis_postgres.py
```

---

## 🔄 Database Migrations

### Run Migrations

**For services with database schemas:**

```bash
# Chat service
cd chat-service
# Migration handled automatically on startup

# Travel planner service
cd travel-planner-service
# Migration handled automatically on startup

# Transport service
cd transport-service
# Migration handled automatically on startup
```

**Or using Docker Compose:**
```bash
# Migrations run automatically when starting services
docker-compose up -d chat-migrations planner-migrations transport-migrations
```

---

## 📊 Service-Specific Redis Database Allocation

| Service | Redis DB | Purpose |
|---------|----------|---------|
| chat-service | 0 | Session data, cache |
| travel-planner-service | 1 | Fanout cache (sightseeing + dining results) |
| transport-service | 2 | Route cache, optimization results |
| dining-service | 4 | Restaurant suggestions cache |
| user-service | 0 | User sessions |

**Why separate databases?**
- Easier debugging (can clear one service's cache without affecting others)
- Better isolation
- Simpler monitoring

---

## 🐛 Troubleshooting

### Redis Issues

**Connection Refused:**
```bash
# Check if Redis is running
docker-compose ps redis
# OR
sudo service redis-server status

# Check port
netstat -an | grep 6379

# Test connection
redis-cli ping
```

**Fix:**
- Start Redis: `docker-compose up -d redis`
- Or: `sudo service redis-server start`

### PostgreSQL Issues

**Connection Refused:**
```bash
# Check if PostgreSQL is running
docker-compose ps user-db
# OR
sudo service postgresql status

# Check port
netstat -an | grep 5432
```

**Authentication Failed:**
- Verify username/password in connection URL
- Check `pg_hba.conf` for allowed connections
- Ensure database exists: `psql -U postgres -l`

**Database doesn't exist:**
```bash
# Create it
docker exec -it $(docker-compose ps -q user-db) createdb -U app travel
# OR
psql -U postgres -c "CREATE DATABASE travel OWNER app;"
```

### Services Not Connecting

**Check environment variables:**
```bash
# In service directory
cat .env | grep -E "REDIS_URL|DATABASE_URL"
```

**Test from Python:**
```python
import os
from dotenv import load_dotenv

load_dotenv()
print("REDIS_URL:", os.getenv("REDIS_URL"))
print("DATABASE_URL:", os.getenv("DATABASE_URL"))
```

---

## 📈 Performance Tips

### Redis

1. **Monitor memory usage:**
   ```bash
   redis-cli info memory
   ```

2. **Set appropriate TTL:**
   - Sightseeing results: 300s (5 minutes)
   - Dining suggestions: 300s (5 minutes)
   - Transport routes: 600s (10 minutes)

3. **Clear cache if needed:**
   ```bash
   # Clear specific database
   redis-cli -n 0 FLUSHDB
   
   # Clear all databases (CAUTION!)
   redis-cli FLUSHALL
   ```

### PostgreSQL

1. **Monitor connections:**
   ```sql
   SELECT count(*) FROM pg_stat_activity;
   ```

2. **Check slow queries:**
   ```sql
   SELECT * FROM pg_stat_statements 
   ORDER BY mean_exec_time DESC 
   LIMIT 10;
   ```

3. **Vacuum regularly:**
   ```bash
   docker exec -it $(docker-compose ps -q user-db) vacuumdb -U app -d travel
   ```

---

## 🚀 Quick Start Checklist

- [ ] Start Redis and PostgreSQL
  ```bash
  docker-compose up -d redis user-db
  ```

- [ ] Verify services are running
  ```bash
  docker-compose ps
  ```

- [ ] Test connections
  ```bash
  python test_redis_postgres.py
  ```

- [ ] Update .env files with correct URLs
  - Use `localhost:6379` for local development
  - Use `redis:6379` for Docker network

- [ ] Start your services
  ```bash
  # Individual service
  cd chat-service
  python main.py
  
  # Or all services via Docker
  docker-compose up -d
  ```

- [ ] Monitor logs
  ```bash
  docker-compose logs -f
  ```

---

## 📚 Additional Resources

- [Redis Documentation](https://redis.io/documentation)
- [PostgreSQL Documentation](https://www.postgresql.org/docs/)
- [asyncpg Documentation](https://magicstack.github.io/asyncpg/)
- [aioredis Documentation](https://aioredis.readthedocs.io/)

---

## 🎯 Next Steps

Once Redis and PostgreSQL are configured:

1. ✅ Run the test script to verify connections
2. ✅ Start services individually or via Docker Compose
3. ✅ Monitor performance improvements
4. ✅ Check cache hit rates in logs
5. ✅ Review database tables created by migrations

**Expected Performance Improvements:**
- 60-80% reduction in API calls (due to caching)
- 2-5x faster response times (cache hits)
- Better reliability (persistent data)

---

**Configuration Guide Version:** 1.0  
**Last Updated:** December 26, 2025
