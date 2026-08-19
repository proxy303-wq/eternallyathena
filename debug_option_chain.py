"""
Debug Option Chain API Response
"""
import os
import requests
import json
from dotenv import load_dotenv
load_dotenv()

headers = {
    'access-token': os.environ.get('DHAN_ACCESS_TOKEN'),
    'client-id': os.environ.get('DHAN_CLIENT_ID'),
    'Content-Type': 'application/json'
}

print("="*60)
print("🔍 DEBUG OPTION CHAIN API")
print("="*60)

sec_id = 13
expiry = "2026-08-25"

# Try different parameter combinations
test_cases = [
    {"UnderlyingScrip": sec_id, "Expiry": expiry, "UnderlyingSeg": "IDX_I"},
    {"UnderlyingScrip": sec_id, "Expiry": expiry, "UnderlyingSeg": "NSE_FNO"},
    {"underlying_security_id": sec_id, "expiry": expiry, "underlying_segment": "IDX_I"},
    {"security_id": sec_id, "expiry": expiry, "exchange_segment": "NSE_FNO"},
]

for i, payload in enumerate(test_cases, 1):
    print(f"\n🔸 Test {i}: {json.dumps(payload)}")
    try:
        response = requests.post(
            "https://api.dhan.co/v2/optionchain",
            headers=headers,
            json=payload,
            timeout=10
        )
        print(f"   Status: {response.status_code}")
        if response.status_code == 200:
            data = response.json()
            print(f"   Response keys: {list(data.keys())}")
            if data.get('data'):
                if isinstance(data['data'], dict):
                    print(f"   Data keys: {list(data['data'].keys())}")
                    # Check if it's the option chain
                    if 'last_price' in data['data']:
                        print("   ⚠️ This looks like quote data, not option chain")
                        print(f"   Data: {json.dumps(data['data'], indent=2)[:500]}")
                    else:
                        strikes = list(data['data'].keys())
                        print(f"   ✅ Option chain with {len(strikes)} strikes")
                        if strikes:
                            print(f"   Sample strikes: {strikes[:5]}")
                else:
                    print(f"   Data type: {type(data['data'])}")
        else:
            print(f"   ❌ Error: {response.text[:200]}")
    except Exception as e:
        print(f"   ❌ Exception: {e}")

print("\n" + "="*60)