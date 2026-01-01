#!/usr/bin/env python3
"""
Automated service starter for integration testing
Starts all required services in the background and runs tests
"""

import subprocess
import time
import sys
import os
import signal
from pathlib import Path

# Service configurations
SERVICES = [
    {"name": "Dining", "path": "dining-service", "port": 8008},
    {"name": "Sightseeing", "path": "sightseeing-service", "port": 8007},
    {"name": "Transport", "path": "transport-service", "port": 8010},
    {"name": "Travel Planner", "path": "travel-planner-service", "port": 8005},
]

PROJECT_ROOT = Path(__file__).parent
processes = []

def print_header(text):
    print(f"\n{'='*70}")
    print(f"{text.center(70)}")
    print(f"{'='*70}\n")

def print_info(text):
    print(f"ℹ {text}")

def print_success(text):
    print(f"✓ {text}")

def print_error(text):
    print(f"✗ {text}")

def cleanup_processes():
    """Terminate all started processes."""
    print_info("Stopping services...")
    for proc in processes:
        if proc.poll() is None:  # Still running
            try:
                proc.terminate()
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
    print_success("All services stopped")

def signal_handler(sig, frame):
    """Handle Ctrl+C gracefully."""
    print("\n\nInterrupted by user. Cleaning up...")
    cleanup_processes()
    sys.exit(0)

def start_service(service):
    """Start a single service in the background."""
    service_path = PROJECT_ROOT / service["path"]
    
    if not service_path.exists():
        print_error(f"Service path not found: {service_path}")
        return None
    
    print_info(f"Starting {service['name']} on port {service['port']}...")
    
    env = os.environ.copy()
    env["PORT"] = str(service["port"])
    
    # Disable database for travel-planner-service during testing
    if service["name"] == "Travel Planner":
        env["DATABASE_URL"] = "disabled"
        print_info("  → Database persistence disabled for testing")
    
    try:
        # Start service process
        proc = subprocess.Popen(
            [sys.executable, "main.py"],
            cwd=str(service_path),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if sys.platform == "win32" else 0
        )
        
        print_success(f"{service['name']} started (PID: {proc.pid})")
        return proc
        
    except Exception as e:
        print_error(f"Failed to start {service['name']}: {str(e)}")
        return None

def check_services_health():
    """Check if all services are responding."""
    import socket
    
    print_info("Checking service health...")
    all_healthy = True
    
    for service in SERVICES:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(1)
        result = sock.connect_ex(("localhost", service["port"]))
        sock.close()
        
        if result == 0:
            print_success(f"{service['name']:20s} - Port {service['port']} is open")
        else:
            print_error(f"{service['name']:20s} - Port {service['port']} is closed")
            all_healthy = False
    
    return all_healthy

def main():
    """Main execution flow."""
    signal.signal(signal.SIGINT, signal_handler)
    
    print_header("AUTOMATED SERVICE STARTER & TESTER")
    
    print_info("This script will:")
    print_info("  1. Start all required services")
    print_info("  2. Wait for services to initialize")
    print_info("  3. Check service health")
    print_info("  4. Optionally run integration tests")
    print_info("  5. Keep services running or stop them")
    
    input("\nPress Enter to continue...")
    
    # Start all services
    print_header("STARTING SERVICES")
    
    for service in SERVICES:
        proc = start_service(service)
        if proc:
            processes.append(proc)
        else:
            print_error("Failed to start services. Cleaning up...")
            cleanup_processes()
            return 1
    
    # Wait for services to initialize
    print_header("WAITING FOR SERVICES TO INITIALIZE")
    print_info("Waiting 15 seconds for services to start up...")
    
    for i in range(15, 0, -1):
        print(f"\r  {i} seconds remaining...", end="", flush=True)
        time.sleep(1)
    print("\r" + " " * 40 + "\r", end="")
    
    # Check health
    print_header("HEALTH CHECK")
    
    max_retries = 3
    for attempt in range(max_retries):
        if check_services_health():
            print_success("\nAll services are healthy!")
            break
        elif attempt < max_retries - 1:
            print_info(f"\nRetrying in 5 seconds... (Attempt {attempt + 2}/{max_retries})")
            time.sleep(5)
    else:
        print_error("\nSome services failed to start properly")
        print_info("Check the service logs for errors")
        cleanup_processes()
        return 1
    
    # Ask to run tests
    print_header("INTEGRATION TESTS")
    
    response = input("\nDo you want to run integration tests now? (y/n): ").lower().strip()
    
    if response in ["y", "yes"]:
        print_info("Running integration tests...")
        
        try:
            # Check if httpx is installed
            result = subprocess.run(
                [sys.executable, "-c", "import httpx"],
                capture_output=True,
                timeout=5
            )
            
            if result.returncode != 0:
                print_error("httpx module not found. Installing...")
                subprocess.run([sys.executable, "-m", "pip", "install", "httpx"])
            
            # Run tests
            test_result = subprocess.run(
                [sys.executable, "test_integration.py"],
                cwd=str(PROJECT_ROOT)
            )
            
            if test_result.returncode == 0:
                print_success("\nIntegration tests passed!")
            else:
                print_error("\nSome integration tests failed")
        
        except Exception as e:
            print_error(f"Error running tests: {str(e)}")
    
    # Ask to keep services running
    print_header("CLEANUP")
    
    response = input("\nKeep services running? (y/n): ").lower().strip()
    
    if response in ["y", "yes"]:
        print_success("\nServices are still running. Press Ctrl+C to stop them.")
        print_info("\nService URLs:")
        for service in SERVICES:
            print(f"  {service['name']:20s} - http://localhost:{service['port']}")
        
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            print("\n")
    
    cleanup_processes()
    print_success("\nDone!")
    return 0

if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        print_error(f"\nUnexpected error: {str(e)}")
        import traceback
        traceback.print_exc()
        cleanup_processes()
        sys.exit(1)
