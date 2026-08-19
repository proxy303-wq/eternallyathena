"""
Test expiry_list with different parameter styles
"""
import os
from dotenv import load_dotenv
load_dotenv()

from dhanhq import DhanContext, dhanhq

CLIENT_ID = os.environ.get('DHAN_CLIENT_ID', '')
ACCESS_TOKEN = os.environ.get('DHAN_ACCESS_TOKEN', '')

dhan = dhanhq(DhanContext(CLIENT_ID, ACCESS_TOKEN))

print("="*60)
print("🔍 TESTING expiry_list PARAMETERS")
print("="*60)

# Try different parameter combinations
test_cases = [
    {"under_security_id": 13, "under_exchange_segment": "NSE"},
    {"under_security_id": 13, "under_exchange_segment": "IDX_I"},
    {"security_id": 13, "exchange_segment": "NSE"},
    {"security_id": 13, "exchange_segment": "IDX_I"},
    {"underlying_security_id": 13, "underlying_segment": "NSE"},
    {"underlying_security_id": 13, "underlying_segment": "IDX_I"},
    {"underlying_scrip": 13, "underlying_seg": "NSE"},
    {"underlying_scrip": 13, "underlying_seg": "IDX_I"},
]

for i, params in enumerate(test_cases, 1):
    print(f"\n🔸 Test {i}: {params}")
    try:
        result = dhan.expiry_list(**params)
        print(f"   ✅ Result: {result}")
        if result and result.get('data'):
            print(f"   ✅ Found expiries: {result['data'][:3]}")
            break
    except Exception as e:
        print(f"   ❌ Error: {e}")