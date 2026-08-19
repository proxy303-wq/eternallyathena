"""
Test Dhan API - Direct REST Call
"""
import os
import requests
import json
from dotenv import load_dotenv
load_dotenv()

CLIENT_ID = os.environ.get('DHAN_CLIENT_ID', '')
ACCESS_TOKEN = os.environ.get('DHAN_ACCESS_TOKEN', '')

if not CLIENT_ID or not ACCESS_TOKEN:
    print("❌ CLIENT_ID or ACCESS_TOKEN not found in .env")
    exit()

print("="*60)
print("🔍 DHAN API - DIRECT REST CALL")
print("="*60)

# The correct endpoint from the docs
url = "https://api.dhan.co/v2/optionchain/expirylist"

headers = {
    "access-token": ACCESS_TOKEN,
    "client-id": CLIENT_ID,
    "Content-Type": "application/json"
}

# Using the correct parameter names from the docs
payload = {
    "UnderlyingScrip": 26000,
    "UnderlyingSeg": "IDX_I"  # IDX_I is for indices
}

print(f"📅 Request: {json.dumps(payload, indent=2)}")
print(f"🔗 URL: {url}")
print(f"📋 Headers: access-token=***, client-id={CLIENT_ID}")

try:
    response = requests.post(url, headers=headers, json=payload, timeout=10)
    print(f"\n📊 Status Code: {response.status_code}")
    
    if response.status_code == 200:
        data = response.json()
        print(f"📊 Response: {json.dumps(data, indent=2)}")
        
        if data.get('data'):
            print(f"\n✅ Found expiries: {data['data']}")
        else:
            print("\n⚠️ No expiries found (market might be closed or wrong parameters)")
    else:
        print(f"❌ Error {response.status_code}: {response.text}")
        
except requests.exceptions.Timeout:
    print("❌ Request timed out")
except Exception as e:
    print(f"❌ Error: {e}")

print("\n" + "="*60)