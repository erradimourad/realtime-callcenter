#!/usr/bin/env bash

# Quick Agent Phone Test Script
# Run this to verify agent phone availability

echo "🧪 Testing Agent Phone Availability"
echo "=================================="

AGENT_NUMBER="+97451117331"
echo "Testing agent number: $AGENT_NUMBER"

echo ""
echo "📋 Pre-Transfer Checklist:"
echo "1. ✅ Is the agent phone ($AGENT_NUMBER) powered on?"
echo "2. ✅ Does it have cellular coverage?"
echo "3. ✅ Is it set to accept calls from unknown numbers?"
echo "4. ✅ Is the agent currently available (not on another call)?"
echo "5. ✅ Can the agent hear and answer calls normally?"

echo ""
echo "🔧 Test Commands (run these manually):"
echo "1. Call the agent number directly from your personal phone"
echo "2. Verify the agent can answer and hear you clearly"
echo "3. If successful, try the transfer again"

echo ""
echo "⚠️  Common Issues:"
echo "• 486#560486 = Phone is busy or rejecting calls"
echo "• 503#560503 = Phone unreachable or invalid number"
echo "• Some carriers block automated calls from ACS"

echo ""
echo "💡 Alternative Testing:"
echo "• Try a different agent phone number"
echo "• Test during off-peak hours"
echo "• Ensure agent phone accepts international calls"
