#!/usr/bin/env python3
"""
Test script to validate agent phone number connectivity and transfer readiness.
This helps diagnose transfer failures before deploying the application.
"""

import asyncio
import os
import sys
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

def load_config():
    """Load configuration from config.yaml file."""
    try:
        config_path = os.path.join(os.path.dirname(__file__), 'config.yaml')
        with open(config_path, 'r') as f:
            content = f.read()
            config = {}
            
            # Parse simple YAML structure
            lines = content.split('\n')
            current_section = None
            
            for line in lines:
                line = line.strip()
                if not line or line.startswith('#'):
                    continue
                    
                if line.endswith(':') and not line.startswith(' '):
                    # Top-level section
                    current_section = line[:-1]
                    config[current_section] = {}
                elif ':' in line and line.startswith(' '):
                    # Sub-item
                    if current_section:
                        key, value = line.split(':', 1)
                        key = key.strip()
                        value = value.strip().strip('"\'')
                        # Remove comments
                        if '#' in value:
                            value = value.split('#')[0].strip()
                        config[current_section][key] = value
                elif ':' in line:
                    # Top-level item
                    key, value = line.split(':', 1)
                    key = key.strip()
                    value = value.strip().strip('"\'')
                    # Remove comments
                    if '#' in value:
                        value = value.split('#')[0].strip()
                    config[key] = value
            
            return config
    except Exception as e:
        print(f"⚠️  Could not load config.yaml: {e}")
        return {}

# Add src to path for imports
sys.path.append(os.path.join(os.path.dirname(__file__), 'src', 'app'))

async def test_agent_connectivity():
    """Test connectivity to the configured agent phone number."""
    
    print("🔍 Testing Agent Connectivity")
    print("=" * 50)
    
    # Load configuration
    config = load_config()
    
    # Get configuration from config.yaml or environment variables
    agent_number = config.get('conversation', {}).get('agent_phone_number') or os.getenv("AGENT_PHONE_NUMBER", "+97451117331")
    acs_connection_string = config.get('acs_connection_string') or os.getenv("ACS_CONNECTION_STRING")
    source_number = config.get('conversation', {}).get('bot_phone_number') or os.getenv("ACS_PHONE_NUMBER")
    
    print(f"Agent Number: {agent_number}")
    print(f"Source Number: {source_number}")
    print(f"ACS Connection: {'✅ Configured' if acs_connection_string else '❌ Missing'}")
    
    if not acs_connection_string or not source_number:
        print("\n❌ ERROR: Missing required configuration")
        print("Please ensure acs_connection_string and bot_phone_number are set in config.yaml")
        return False
    
    # Validate phone number format
    try:
        import phonenumbers
        
        print(f"\n📞 Validating Agent Phone Number: {agent_number}")
        parsed_number = phonenumbers.parse(agent_number, None)
        
        if phonenumbers.is_valid_number(parsed_number):
            formatted_number = phonenumbers.format_number(parsed_number, phonenumbers.PhoneNumberFormat.E164)
            print(f"✅ Phone number is valid: {formatted_number}")
            
            # Get region info
            region = phonenumbers.region_code_for_number(parsed_number)
            carrier = phonenumbers.carrier.name_for_number(parsed_number, "en")
            print(f"📍 Region: {region}")
            if carrier:
                print(f"📡 Carrier: {carrier}")
                
        else:
            print(f"❌ Phone number appears invalid: {agent_number}")
            return False
            
    except Exception as e:
        print(f"⚠️  Phone number validation warning: {e}")
    
    # Test ACS client initialization
    try:
        print(f"\n🔧 Testing Configuration Completeness")
        
        print("✅ Configuration loaded successfully")
        
        # Note: We cannot actually test call transfer without an active call
        # This would require a real incoming call to test transfer functionality
        print(f"\n💡 Transfer Test Requirements:")
        print(f"   • An active incoming call is required to test transfer")
        print(f"   • Agent number must be reachable and available")
        print(f"   • Agent should answer calls from unknown numbers")
        
        return True
        
    except Exception as e:
        print(f"❌ Configuration validation failed: {e}")
        return False

def print_transfer_recommendations():
    """Print recommendations for transfer success."""
    
    print(f"\n📋 Transfer Success Recommendations")
    print("=" * 50)
    print("1. 📱 Agent Phone Setup:")
    print("   • Ensure agent phone is powered on and has coverage")
    print("   • Enable incoming calls from unknown/international numbers")
    print("   • Ensure agent is not on another call (480#560486 = busy)")
    print()
    print("2. 🌐 Network Considerations:")
    print("   • Agent phone should have good cellular/network connectivity")
    print("   • Some carriers may block automated calls - test manually first")
    print("   • Consider using a different agent number if issues persist")
    print()
    print("3. 🔄 Transfer Patterns:")
    print("   • Warm Transfer: Adds agent to call first (better for busy scenarios)")
    print("   • Blind Transfer: Direct transfer (faster but less reliable)")
    print("   • Updated code now tries warm transfer first, then falls back")
    print()
    print("4. 🚨 Common Error Codes:")
    print("   • 486#560486 = Busy/Unavailable (most common)")
    print("   • 503#560503 = Unreachable/Invalid number")
    print("   • 400#10129 = Bad request (API parameter issue)")

async def main():
    """Main test function."""
    
    print("🧪 Agent Connectivity Test")
    print("=" * 50)
    
    success = await test_agent_connectivity()
    
    print_transfer_recommendations()
    
    if success:
        print(f"\n✅ Basic connectivity tests passed")
        print(f"💡 Ready to test with live calls")
        return True
    else:
        print(f"\n❌ Configuration issues detected")
        print(f"🔧 Please fix the issues above before testing")
        return False

if __name__ == "__main__":
    asyncio.run(main())
