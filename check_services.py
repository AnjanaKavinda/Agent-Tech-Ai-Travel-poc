#!/usr/bin/env python3
"""
Quick service health checker
"""

import asyncio
import httpx

SERVICES = {
    "Travel Planner": "http://localhost:8005",
    "Dining": "http://localhost:8008", 
    "Sightseeing": "http://localhost:8007",
    "Transport": "http://localhost:8010",
}

async def check_service(name: str, url: str) -> bool:
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            response = await client.get(f"{url}/health")
            if response.status_code == 200:
                print(f"✓ {name:20s} - HEALTHY")
                return True
            else:
                print(f"✗ {name:20s} - Status {response.status_code}")
                return False
    except httpx.ConnectError:
        print(f"✗ {name:20s} - NOT RUNNING")
        return False
    except Exception as e:
        print(f"✗ {name:20s} - ERROR: {str(e)}")
        return False

async def main():
    print("\n" + "="*60)
    print("SERVICE HEALTH CHECK")
    print("="*60 + "\n")
    
    results = []
    for name, url in SERVICES.items():
        result = await check_service(name, url)
        results.append(result)
    
    print("\n" + "="*60)
    if all(results):
        print("✓ ALL SERVICES ARE HEALTHY")
        print("\nYou can now run: python test_integration.py")
    else:
        print("✗ SOME SERVICES ARE NOT RUNNING")
        print("\nTo start services:")
        print("  Option 1: docker-compose up -d")
        print("  Option 2: powershell .\\start_services_for_test.ps1")
    print("="*60 + "\n")

if __name__ == "__main__":
    asyncio.run(main())
