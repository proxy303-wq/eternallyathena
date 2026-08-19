
"""
Check Dhan Account Profile and Expiries
"""
import os
import requests
import json
from dotenv import load_dotenv
load_dotenv()

CLIENT_ID = os.environ.get('DHAN_CLIENT_ID', '')
ACCESS_TOKEN = os.environ.get('DHAN_ACCESS_TOKEN', '')

print("="*60)
print("🔍 DHAN API - ACCOUNT CHECK")
print("="*60)

headers = {
    "access-token": ACCESS_TOKEN,
    "Content-Type": "application/json"
}

# 1. Check Profile
print("\n📋 Checking Profile...")
try:
    response = requests.get(
        "https://api.dhan.co/v2/profile",
        headers=headers,
        timeout=10
    )
    print(f"Profile Status: {response.status_code}")
    if response.status_code == 200:
        print(f"Profile: {json.dumps(response.json(), indent=2)}")
    else:
        print(f"Error: {response.text}")
except Exception as e:
    print(f"Error: {e}")

# 2. Check Fund Limits
print("\n💰 Checking Fund Limits...")
try:
    response = requests.get(
        "https://api.dhan.co/v2/fundlimit",
        headers=headers,
        timeout=10
    )
    print(f"Fund Limit Status: {response.status_code}")
    if response.status_code == 200:
        print(f"Funds: {json.dumps(response.json(), indent=2)}")
    else:
        print(f"Error: {response.text}")
except Exception as e:
    print(f"Error: {e}")

# 3. Try different exchange segments for expiries
print("\n📅 Trying different exchange segments...")

segments = ["IDX_I", "NSE_FNO", "NSE_EQ"]
for seg in segments:
    print(f"\n🔸 Trying UnderlyingSeg='{seg}'...")
    try:
        response = requests.post(
            "https://api.dhan.co/v2/optionchain/expirylist",
            headers=headers,
            json={"UnderlyingScrip": 26000, "UnderlyingSeg": seg},
            timeout=10
        )
        print(f"   Status: {response.status_code}")
        if response.status_code == 200:
            data = response.json()
            if data.get('data'):
                print(f"   ✅ Found: {data['data']}")
            else:
                print(f"   ⚠️ No data: {data}")
        else:
            print(f"   ❌ Error: {response.text}")
    except Exception as e:
        print(f"   ❌ Error: {e}")

print("\n" + "="*60)