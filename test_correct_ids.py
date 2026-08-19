
"""
Test Option Chain with Correct Security IDs
"""
import os
import requests
from dotenv import load_dotenv
load_dotenv()

CLIENT_ID = os.environ.get('DHAN_CLIENT_ID', '')
ACCESS_TOKEN = os.environ.get('DHAN_ACCESS_TOKEN', '')

headers = {
    'access-token': ACCESS_TOKEN,
    'client-id': CLIENT_ID,
    'Content-Type': 'application/json'
}

print("="*60)
print("🔍 TESTING OPTION CHAIN WITH CORRECT IDs")
print("="*60)

# Correct security IDs based on instrument master
test_ids = {
    "NIFTY 50": 13,
    "BANKNIFTY": 15,  # or 26009
    "FINNIFTY": 26034,
    "NIFTY NEXT 50": 16
}

for name, sec_id in test_ids.items():
    print(f"\n📊 Testing: {name} (Security ID: {sec_id})")
    
    # Test expiry list
    payload = {"UnderlyingScrip": sec_id, "UnderlyingSeg": "IDX_I"}
    try:
        response = requests.post(
            "https://api.dhan.co/v2/optionchain/expirylist",
            headers=headers,
            json=payload,
            timeout=10
        )
        print(f"   Status: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            if data.get('data'):
                print(f"   ✅ Found expiries: {data['data'][:5]}...")
                
                # Test option chain with first expiry
                expiry = data['data'][0]
                print(f"   Getting option chain for expiry: {expiry}")
                
                chain_payload = {
                    "UnderlyingScrip": sec_id,
                    "Expiry": expiry,
                    "UnderlyingSeg": "IDX_I"
                }
                chain_response = requests.post(
                    "https://api.dhan.co/v2/optionchain",
                    headers=headers,
                    json=chain_payload,
                    timeout=10
                )
                if chain_response.status_code == 200:
                    chain_data = chain_response.json()
                    if chain_data.get('data'):
                        strikes = list(chain_data['data'].keys())
                        print(f"   ✅ Option chain: {len(strikes)} strikes available")
                        print(f"   Sample strikes: {strikes[:5]}")
                    else:
                        print(f"   ⚠️ No option chain data")
                else:
                    print(f"   ❌ Option chain error: {chain_response.status_code}")
            else:
                print(f"   ⚠️ No expiries found (market might be closed)")
        else:
            print(f"   ❌ Error: {response.text}")
    except Exception as e:
        print(f"   ❌ Exception: {e}")

print("\n" + "="*60)