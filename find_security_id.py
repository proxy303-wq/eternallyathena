"""
Download Instrument Master to Find NIFTY Security ID
"""
import os
import requests
import csv
import io
from dotenv import load_dotenv
load_dotenv()

print("="*60)
print("🔍 FINDING NIFTY SECURITY ID")
print("="*60)

# Download the instrument master CSV
url = "https://images.dhan.co/api-data/api-scrip-master.csv"

try:
    response = requests.get(url, timeout=30)
    if response.status_code == 200:
        content = response.content.decode('utf-8')
        csv_reader = csv.DictReader(io.StringIO(content))
        
        # Look for NIFTY
        nifty_found = []
        for row in csv_reader:
            if 'NIFTY' in row.get('SM_SYMBOL_NAME', '').upper():
                nifty_found.append({
                    'symbol': row.get('SM_SYMBOL_NAME', ''),
                    'security_id': row.get('SEM_SMST_SECURITY_ID', ''),
                    'segment': row.get('SEM_EXM_EXCH_ID', ''),
                    'instrument': row.get('SEM_INSTRUMENT_NAME', '')
                })
                if len(nifty_found) >= 10:
                    break
        
        if nifty_found:
            print("\n✅ Found NIFTY entries:")
            for entry in nifty_found:
                print(f"   Symbol: {entry['symbol']}")
                print(f"   Security ID: {entry['security_id']}")
                print(f"   Segment: {entry['segment']}")
                print(f"   Instrument: {entry['instrument']}")
                print("-" * 40)
        else:
            print("❌ NIFTY not found in instrument master")
            
        # Also look for indices
        print("\n🔍 Searching for INDEX entries...")
        csv_reader = csv.DictReader(io.StringIO(content))
        index_found = []
        for row in csv_reader:
            if row.get('SEM_INSTRUMENT_NAME', '') == 'INDEX':
                index_found.append({
                    'symbol': row.get('SM_SYMBOL_NAME', ''),
                    'security_id': row.get('SEM_SMST_SECURITY_ID', ''),
                    'segment': row.get('SEM_EXM_EXCH_ID', '')
                })
                if len(index_found) >= 5:
                    break
        
        if index_found:
            print("\n✅ Found INDEX entries:")
            for entry in index_found:
                print(f"   Symbol: {entry['symbol']}")
                print(f"   Security ID: {entry['security_id']}")
                print(f"   Segment: {entry['segment']}")
                print("-" * 40)
                
    else:
        print(f"❌ Failed to download instrument master: {response.status_code}")
        
except Exception as e:
    print(f"❌ Error: {e}")

print("\n" + "="*60)