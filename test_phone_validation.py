#!/usr/bin/env python3
"""
Test script to validate phone number format and check for potential issues
with the transfer target number.
"""

def test_phone_number_validation():
    """Test phone number validation using the same logic as Microsoft's implementation"""
    try:
        import phonenumbers
        from phonenumbers import PhoneNumberFormat
        
        # Test numbers
        test_numbers = [
            "+97471881000",  # Current target number (Qatar)
            "+14155552222",  # US number (for comparison)
            "+33123456789",  # French number
            "97471881000",   # Without + prefix
            "+974-7188-1000", # With dashes
        ]
        
        print("=== Phone Number Validation Test ===")
        print()
        
        for number in test_numbers:
            print(f"Testing: {number}")
            try:
                # Parse and validate the phone number
                parsed_number = phonenumbers.parse(number, None)
                is_valid = phonenumbers.is_valid_number(parsed_number)
                is_possible = phonenumbers.is_possible_number(parsed_number)
                
                # Get country and region info
                country_code = parsed_number.country_code
                region = phonenumbers.region_code_for_country_code(country_code)
                
                # Format in different styles
                e164 = phonenumbers.format_number(parsed_number, PhoneNumberFormat.E164)
                international = phonenumbers.format_number(parsed_number, PhoneNumberFormat.INTERNATIONAL)
                national = phonenumbers.format_number(parsed_number, PhoneNumberFormat.NATIONAL)
                
                print(f"  ✓ Parsed successfully")
                print(f"  ✓ Valid: {is_valid}")
                print(f"  ✓ Possible: {is_possible}")
                print(f"  ✓ Country Code: {country_code}")
                print(f"  ✓ Region: {region}")
                print(f"  ✓ E164 Format: {e164}")
                print(f"  ✓ International: {international}")
                print(f"  ✓ National: {national}")
                
                # Check number type
                number_type = phonenumbers.number_type(parsed_number)
                type_names = {
                    phonenumbers.PhoneNumberType.MOBILE: "MOBILE",
                    phonenumbers.PhoneNumberType.FIXED_LINE: "FIXED_LINE",
                    phonenumbers.PhoneNumberType.FIXED_LINE_OR_MOBILE: "FIXED_LINE_OR_MOBILE",
                    phonenumbers.PhoneNumberType.TOLL_FREE: "TOLL_FREE",
                    phonenumbers.PhoneNumberType.PREMIUM_RATE: "PREMIUM_RATE",
                    phonenumbers.PhoneNumberType.SHARED_COST: "SHARED_COST",
                    phonenumbers.PhoneNumberType.VOIP: "VOIP",
                    phonenumbers.PhoneNumberType.PERSONAL_NUMBER: "PERSONAL_NUMBER",
                    phonenumbers.PhoneNumberType.PAGER: "PAGER",
                    phonenumbers.PhoneNumberType.UAN: "UAN",
                    phonenumbers.PhoneNumberType.UNKNOWN: "UNKNOWN",
                }
                print(f"  ✓ Type: {type_names.get(number_type, 'UNKNOWN')}")
                
            except Exception as e:
                print(f"  ✗ Error: {e}")
            
            print()
        
        print("=== Azure Communication Services Compatibility Notes ===")
        print("1. Phone numbers must be in E.164 format (+[country code][number])")
        print("2. The target number must be reachable from your ACS resource region")
        print("3. Some regions may have restrictions on outbound calling")
        print("4. Error 503/560503 often indicates:")
        print("   - Target number is not reachable")
        print("   - Number format is invalid")
        print("   - Regional calling restrictions")
        print("   - Target number is blocked or unavailable")
        print()
        print("=== Recommendations ===")
        print("1. Try testing with a US number (+1 prefix) first")
        print("2. Verify the Qatar number (+974) is actually reachable")
        print("3. Check if your ACS resource allows international calling")
        print("4. Consider using a virtual number for testing")
        
    except ImportError:
        print("Error: phonenumbers library not installed")
        print("Run: pip install phonenumbers")

if __name__ == "__main__":
    test_phone_number_validation()
