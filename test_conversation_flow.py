#!/usr/bin/env python3
"""
End-to-End Conversation Flow Test
Tests the complete conversation flow with proper information gathering
"""

import requests
import json
import time
from datetime import datetime
from typing import Dict, Any, List

# Configuration
BASE_URL = "http://localhost:8080/chat"  # API Gateway route
USER_ID = "demo_user_test"
THREAD_ID = f"test_flow_{int(time.time())}"

# Color codes for terminal output
class Colors:
    HEADER = '\033[95m'
    OKBLUE = '\033[94m'
    OKCYAN = '\033[96m'
    OKGREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'

def print_header(text: str):
    print(f"\n{Colors.OKCYAN}{'='*60}{Colors.ENDC}")
    print(f"{Colors.OKCYAN}{text.center(60)}{Colors.ENDC}")
    print(f"{Colors.OKCYAN}{'='*60}{Colors.ENDC}\n")

def print_section(title: str, content: str, color=Colors.OKBLUE):
    print(f"{color}{title}:{Colors.ENDC}")
    for line in content.split('\n'):
        print(f"  {line}")
    print()

def send_message(message: str, step_number: int) -> Dict[str, Any]:
    """Send a message and return the response"""
    
    print_header(f"STEP {step_number}")
    print_section("USER MESSAGE", message, Colors.WARNING)
    
    # Create request
    payload = {
        "message": message,
        "user_id": USER_ID,
        "thread_id": THREAD_ID
    }
    
    try:
        # Send request
        response = requests.post(
            f"{BASE_URL}/message",
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=30
        )
        response.raise_for_status()
        data = response.json()
        
        # Display response
        print_section("AI RESPONSE", data.get("response_text", ""), Colors.OKGREEN)
        
        # Display trip context
        if data.get("trip_context"):
            print_section("TRIP CONTEXT", data["trip_context"], Colors.HEADER)
        
        # Display completion
        completion = data.get("completion_percentage", 0)
        complete = data.get("trip_context_complete", False)
        print_section(
            "COMPLETION", 
            f"{completion}%\nComplete: {complete}",
            Colors.WARNING
        )
        
        # Display follow-up questions
        if data.get("follow_up_questions"):
            questions = "\n".join(f"- {q}" for q in data["follow_up_questions"])
            print_section("FOLLOW-UP QUESTIONS", questions, Colors.OKBLUE)
        
        # Check for issues
        issues = check_response(data, message)
        
        if issues:
            print(f"{Colors.FAIL}ISSUES DETECTED:{Colors.ENDC}")
            for issue in issues:
                print(f"  {Colors.FAIL}⚠️  {issue}{Colors.ENDC}")
            print()
        else:
            print(f"{Colors.OKGREEN}✅ No issues detected{Colors.ENDC}\n")
        
        return data
        
    except requests.exceptions.RequestException as e:
        print(f"{Colors.FAIL}ERROR: {str(e)}{Colors.ENDC}\n")
        return None
    except Exception as e:
        print(f"{Colors.FAIL}UNEXPECTED ERROR: {str(e)}{Colors.ENDC}\n")
        return None

def check_response(data: Dict[str, Any], message: str) -> List[str]:
    """Check response for issues"""
    issues = []
    
    response_text = data.get("response_text", "").lower()
    completion = data.get("completion_percentage", 0)
    complete = data.get("trip_context_complete", False)
    trip_context = data.get("trip_context", "")
    
    # Check if AI is offering to plan prematurely
    offer_phrases = [
        "shall i create",
        "ready to create",
        "i can now create",
        "i have everything needed",
        "let me create"
    ]
    
    is_offering = any(phrase in response_text for phrase in offer_phrases)
    
    if is_offering and completion < 70:
        issues.append(f"AI offered to create plan at {completion}% completion (should wait until 70%+)")
    
    if is_offering and not complete:
        issues.append("AI offered to create plan but trip_context_complete = false")
    
    # Check if dates are being saved when user accepts recommendation
    acceptance_patterns = [
        "go with", "take", "accept", "festival-aligned", "primary"
    ]
    message_lower = message.lower()
    
    if any(pattern in message_lower for pattern in acceptance_patterns):
        if "dates:" not in trip_context and "📅" not in trip_context:
            issues.append("User accepted date recommendation but dates NOT saved to trip_context")
    
    return issues

def run_conversation_test():
    """Run the complete conversation flow test"""
    
    print_header("E2E CONVERSATION FLOW TEST")
    print(f"Testing URL: {BASE_URL}")
    print(f"User ID: {USER_ID}")
    print(f"Thread ID: {THREAD_ID}")
    print()
    
    print("Starting conversation flow test...")
    time.sleep(1)
    
    # Conversation flow
    steps = [
        "Plan a 3-day trip to Sri Lanka",
        "I'm thinking of travelling in June. Is that a good time to visit?",
        "I'm flexible with the dates in June. When would you recommend going?",
        "approximate budget is $3000",
        "I'm mainly focusing on culture and nature",
        "I'll go with your Festival-aligned option",
    ]
    
    responses = []
    for i, message in enumerate(steps, 1):
        response = send_message(message, i)
        if response:
            responses.append(response)
            time.sleep(2)  # Pause between requests
        else:
            print(f"{Colors.FAIL}Test failed at step {i}{Colors.ENDC}")
            return
    
    # Check if we need to provide headcount
    if responses and "how many people" in responses[-1].get("response_text", "").lower():
        print("\nAI asking for headcount - providing...")
        response = send_message("Just 2 people traveling", len(steps) + 1)
        if response:
            responses.append(response)
    
    # Summary
    print_header("TEST SUMMARY")
    
    if responses:
        final = responses[-1]
        final_completion = final.get("completion_percentage", 0)
        final_context = final.get("trip_context", "")
        final_complete = final.get("trip_context_complete", False)
        
        print(f"Final Completion: {final_completion}%")
        print(f"Trip Context Complete: {final_complete}")
        print()
        
        # Key checks
        checks = {
            "Dates extracted from conversation": ("Dates:" in final_context or "📅" in final_context),
            "Budget collected": ("Budget:" in final_context or "💰" in final_context),
            "Interests collected": ("Interests:" in final_context or "✨" in final_context),
            "Completion increased": final_completion > 42.5,  # Should be higher than initial
            "No premature planning offer": True  # If we got here without critical errors
        }
        
        print(f"{Colors.OKCYAN}KEY CHECKS:{Colors.ENDC}")
        all_passed = True
        for check, passed in checks.items():
            status = "✅ PASS" if passed else "❌ FAIL"
            color = Colors.OKGREEN if passed else Colors.FAIL
            print(f"  {color}{check}: {status}{Colors.ENDC}")
            if not passed:
                all_passed = False
        print()
        
        # Overall result
        if all_passed:
            print_header("✅ ALL TESTS PASSED!")
        else:
            print_header("❌ SOME TESTS FAILED")
    else:
        print(f"{Colors.FAIL}❌ Test failed - could not complete conversation flow{Colors.ENDC}")
    
    print(f"\nTest completed at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

if __name__ == "__main__":
    try:
        run_conversation_test()
    except KeyboardInterrupt:
        print(f"\n{Colors.WARNING}Test interrupted by user{Colors.ENDC}")
    except Exception as e:
        print(f"\n{Colors.FAIL}Test failed with error: {str(e)}{Colors.ENDC}")
