"""
Quick Option Chain Test for NIFTY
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
print("🔍 NIFTY OPTION CHAIN TEST")
print("="*60)

# NIFTY Security ID: 13
sec_id = 13
segment = "IDX_I"

# Step 1: Get Expiry List
print("\n📅 Step 1: Getting Expiry List...")
payload = {"UnderlyingScrip": sec_id, "UnderlyingSeg": segment}
response = requests.post(
    "https://api.dhan.co/v2/optionchain/expirylist",
    headers=headers,
    json=payload,
    timeout=10
)

print(f"Status: {response.status_code}")
if response.status_code == 200:
    data = response.json()
    expiries = data.get('data', [])
    print(f"✅ Found {len(expiries)} expiries: {expiries[:5]}...")
    
    if expiries:
        # Step 2: Get Option Chain for nearest expiry
        expiry = expiries[0]
        print(f"\n📊 Step 2: Getting Option Chain for {expiry}...")
        
        chain_payload = {
            "UnderlyingScrip": sec_id,
            "Expiry": expiry,
            "UnderlyingSeg": segment
        }
        chain_response = requests.post(
            "https://api.dhan.co/v2/optionchain",
            headers=headers,
            json=chain_payload,
            timeout=10
        )
        
        print(f"Status: {chain_response.status_code}")
        if chain_response.status_code == 200:
            chain_data = chain_response.json()
            if chain_data.get('data'):
                strikes = list(chain_data['data'].keys())
                print(f"✅ Found {len(strikes)} strikes")
                
                # Show first few strikes with data
                print("\n📈 Sample Strike Data:")
                for strike in strikes[:5]:
                    strike_data = chain_data['data'][strike]
                    print(f"\n   Strike: {strike}")
                    if 'ce' in strike_data:
                        ce = strike_data['ce']
                        print(f"      CE: LTP={ce.get('ltp', 'N/A')}, OI={ce.get('oi', 'N/A')}")
                    if 'pe' in strike_data:
                        pe = strike_data['pe']
                        print(f"      PE: LTP={pe.get('ltp', 'N/A')}, OI={pe.get('oi', 'N/A')}")
            else:
                print("⚠️ No option chain data")
        else:
            print(f"❌ Error: {chain_response.text}")
else:
    print(f"❌ Error: {response.text}")

print("\n" + "="*60)