#!/usr/bin/env python3
"""
Simple service health checker using only standard library
"""

import urllib.request
import json
import socket
from urllib.error import URLError

SERVICES = {
    "Travel Planner": ("localhost", 8005),
    "Dining": ("localhost", 8008),
    "Sightseeing": ("localhost", 8007),
    "Transport": ("localhost", 8010),
}

def check_port(host: str, port: int, timeout: int = 2) -> bool:
    """Check if a port is open."""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(timeout)
        result = sock.connect_ex((host, port))
        sock.close()
        return result == 0
    except Exception:
        return False

def check_service(name: str, host: str, port: int) -> bool:
    """Check if a service is healthy."""
    # First check if port is open
    if not check_port(host, port):
        print(f"✗ {name:20s} - NOT RUNNING (Port {port} closed)")
        return False
    
    # Try to hit the health endpoint
    try:
        url = f"http://{host}:{port}/health"
        req = urllib.request.Request(url)
        with urllib.request.urlopen(req, timeout=3) as response:
            if response.status == 200:
                print(f"✓ {name:20s} - HEALTHY (Port {port})")
                return True
            else:
                print(f"✗ {name:20s} - Status {response.status} (Port {port})")
                return False
    except URLError as e:
        print(f"✗ {name:20s} - ERROR: {str(e)} (Port {port})")
        return False
    except Exception as e:
        print(f"✗ {name:20s} - ERROR: {str(e)} (Port {port})")
        return False

def main():
    print("\n" + "="*70)
    print("SERVICE HEALTH CHECK")
    print("="*70 + "\n")
    
    results = []
    for name, (host, port) in SERVICES.items():
        result = check_service(name, host, port)
        results.append(result)
    
    print("\n" + "="*70)
    if all(results):
        print("✓ ALL SERVICES ARE HEALTHY")
        print("\nServices are ready for integration testing!")
        print("Run: py test_integration.py")
    else:
        print("✗ SOME SERVICES ARE NOT RUNNING")
        print("\nTo start services, you have two options:")
        print("\nOption 1 - Using Docker Compose (recommended):")
        print("  docker-compose up -d dining-service sightseeing-service")
        print("  docker-compose up -d transport-service travel-planner-service")
        print("\nOption 2 - Start services manually:")
        print("  Open separate terminals for each service and run:")
        print("    cd dining-service && py main.py")
        print("    cd sightseeing-service && py main.py")
        print("    cd transport-service && py main.py")
        print("    cd travel-planner-service && py main.py")
    print("="*70 + "\n")
    
    return all(results)

if __name__ == "__main__":
    import sys
    success = main()
    sys.exit(0 if success else 1)
