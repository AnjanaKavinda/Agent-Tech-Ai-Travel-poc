#!/bin/bash
# End-to-End Test Script for Conversation Flow
# Run this inside Docker container network

BASE_URL="http://chat-service:8000"
THREAD_ID="test_thread_$(date +%s)"

echo "=========================================="
echo "E2E CONVERSATION FLOW TEST"
echo "Thread ID: $THREAD_ID"
echo "=========================================="

# Step 1: Initial request
echo ""
echo "STEP 1: Plan a 3-day trip to Sri Lanka"
echo "=========================================="
RESPONSE1=$(curl -s -X POST "$BASE_URL/message" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer test_user" \
  -d "{\"message\": \"Plan a 3-day trip to Sri Lanka\", \"thread_id\": \"$THREAD_ID\"}")

echo "Response: $(echo $RESPONSE1 | jq -r '.response_text' | head -c 150)..."
echo "Trip Context: $(echo $RESPONSE1 | jq -r '.trip_context')"
echo "Completion: $(echo $RESPONSE1 | jq -r '.completion_percentage')%"

sleep 2

# Step 2: Ask about June
echo ""
echo "STEP 2: Ask about June timing"
echo "=========================================="
RESPONSE2=$(curl -s -X POST "$BASE_URL/message" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer test_user" \
  -d "{\"message\": \"I'm thinking of travelling in June. Is that a good time to visit?\", \"thread_id\": \"$THREAD_ID\"}")

echo "Response: $(echo $RESPONSE2 | jq -r '.response_text' | head -c 150)..."
echo "Trip Context: $(echo $RESPONSE2 | jq -r '.trip_context')"
echo "Completion: $(echo $RESPONSE2 | jq -r '.completion_percentage')%"

sleep 2

# Step 3: Ask for date recommendations
echo ""
echo "STEP 3: Ask for flexible date recommendations"
echo "=========================================="
RESPONSE3=$(curl -s -X POST "$BASE_URL/message" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer test_user" \
  -d "{\"message\": \"I'm flexible with the dates in June. When would you recommend going?\", \"thread_id\": \"$THREAD_ID\"}")

echo "Response: $(echo $RESPONSE3 | jq -r '.response_text' | head -c 200)..."
echo "Trip Context: $(echo $RESPONSE3 | jq -r '.trip_context')"
echo "Completion: $(echo $RESPONSE3 | jq -r '.completion_percentage')%"

sleep 2

# Step 4: CRITICAL TEST - Accept festival-aligned option
echo ""
echo "STEP 4: CRITICAL - Accept Festival-aligned option"
echo "=========================================="
RESPONSE4=$(curl -s -X POST "$BASE_URL/message" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer test_user" \
  -d "{\"message\": \"I'll go with your Festival-aligned option\", \"thread_id\": \"$THREAD_ID\"}")

echo "Response: $(echo $RESPONSE4 | jq -r '.response_text')"
echo ""
echo "Trip Context: $(echo $RESPONSE4 | jq -r '.trip_context')"
echo "Completion: $(echo $RESPONSE4 | jq -r '.completion_percentage')%"

# Check if dates were extracted
if echo $RESPONSE4 | jq -r '.trip_context' | grep -q "Jun"; then
    echo "✅ SUCCESS: Dates extracted from conversation history!"
else
    echo "❌ FAIL: Dates NOT extracted!"
fi

sleep 2

# Step 5: Provide budget
echo ""
echo "STEP 5: Provide budget"
echo "=========================================="
RESPONSE5=$(curl -s -X POST "$BASE_URL/message" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer test_user" \
  -d "{\"message\": \"approximate budget is \$3000\", \"thread_id\": \"$THREAD_ID\"}")

echo "Response: $(echo $RESPONSE5 | jq -r '.response_text' | head -c 150)..."
echo "Trip Context: $(echo $RESPONSE5 | jq -r '.trip_context')"
echo "Completion: $(echo $RESPONSE5 | jq -r '.completion_percentage')%"

sleep 2

# Step 6: CRITICAL TEST - Provide interests (should NOT offer planning yet)
echo ""
echo "STEP 6: CRITICAL - Provide interests (should ask for headcount, NOT offer planning)"
echo "=========================================="
RESPONSE6=$(curl -s -X POST "$BASE_URL/message" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer test_user" \
  -d "{\"message\": \"I'm mainly focusing on culture and nature\", \"thread_id\": \"$THREAD_ID\"}")

echo "Response: $(echo $RESPONSE6 | jq -r '.response_text')"
echo ""
echo "Trip Context: $(echo $RESPONSE6 | jq -r '.trip_context')"
echo "Completion: $(echo $RESPONSE6 | jq -r '.completion_percentage')%"

# Check if AI is offering planning prematurely
if echo $RESPONSE6 | jq -r '.response_text' | grep -iq "shall i create\|ready to create\|can i create"; then
    echo "❌ FAIL: AI offered planning without headcount!"
else
    echo "✅ SUCCESS: AI correctly asks for missing info!"
fi

sleep 2

# Step 7: Provide headcount
echo ""
echo "STEP 7: Provide headcount (NOW should offer planning)"
echo "=========================================="
RESPONSE7=$(curl -s -X POST "$BASE_URL/message" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer test_user" \
  -d "{\"message\": \"Just 2 of us traveling\", \"thread_id\": \"$THREAD_ID\"}")

echo "Response: $(echo $RESPONSE7 | jq -r '.response_text')"
echo ""
echo "Trip Context: $(echo $RESPONSE7 | jq -r '.trip_context')"
echo "Completion: $(echo $RESPONSE7 | jq -r '.completion_percentage')%"
echo "Complete: $(echo $RESPONSE7 | jq -r '.trip_context_complete')"

# Check if AI NOW offers planning
if echo $RESPONSE7 | jq -r '.response_text' | grep -iq "shall i create\|ready to create\|can i create"; then
    echo "✅ SUCCESS: AI correctly offers planning when all info collected!"
else
    echo "⚠️  UNEXPECTED: AI should offer planning now"
fi

echo ""
echo "=========================================="
echo "TEST COMPLETED"
echo "=========================================="
