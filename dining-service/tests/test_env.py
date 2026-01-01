"""
Quick test script to verify .env file loading
"""
import os
from dotenv import load_dotenv

print("=" * 60)
print("Environment Variable Test")
print("=" * 60)

print(f"\nCurrent working directory: {os.getcwd()}")
print(f"Script location: {os.path.dirname(os.path.abspath(__file__))}")

# Check if .env file exists
env_file = os.path.join(os.path.dirname(__file__), ".env")
print(f"\n.env file path: {env_file}")
print(f".env file exists: {os.path.exists(env_file)}")

# Load .env
print("\nLoading .env file...")
load_dotenv()

# Check REDIS_URL
redis_url = os.getenv("REDIS_URL", "NOT_FOUND")
print(f"\nREDIS_URL from environment: {redis_url}")

# Check other variables
print(f"ROOT_PATH: {os.getenv('ROOT_PATH', 'NOT_FOUND')}")
print(f"APP_PORT: {os.getenv('APP_PORT', 'NOT_FOUND')}")
print(f"GOOGLE_PLACES_API_KEY: {os.getenv('GOOGLE_PLACES_API_KEY', 'NOT_FOUND')[:20]}...")

print("\n" + "=" * 60)

if redis_url == "redis://localhost:6379/4":
    print("✓ REDIS_URL is correctly set to localhost")
elif redis_url == "redis://redis:6379/4":
    print("✗ REDIS_URL is still using Docker hostname 'redis'")
    print("  This will cause 'getaddrinfo failed' error")
    print("  Solution: Make sure .env file is in dining-service directory")
else:
    print(f"? REDIS_URL has unexpected value: {redis_url}")

print("=" * 60)
