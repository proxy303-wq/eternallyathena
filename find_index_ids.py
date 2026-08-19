"""
Find Correct Security IDs for BANKNIFTY, FINNIFTY
"""
import os
import requests
import csv
import io
from dotenv import load_dotenv
load_dotenv()

print("="*60)
print("🔍 FINDING INDEX SECURITY IDs")
print("="*60)

# Download the instrument master
url = "https://images.dhan.co/api-data/api-scrip-master.csv"

try:
    response = requests.get(url, timeout=30)
    if response.status_code == 200:
        content = response.content.decode('utf-8')
        csv_reader = csv.DictReader(io.StringIO(content))
        
        # Look for index instruments
        indices = []
        for row in csv_reader:
            if row.get('SEM_INSTRUMENT_NAME', '') == 'INDEX':
                symbol = row.get('SM_SYMBOL_NAME', '')
                # Look for BANKNIFTY, FINNIFTY, etc.
                if any(x in symbol.upper() for x in ['BANK', 'FIN', 'NIFTY', 'SENSEX']):
                    indices.append({
                        'symbol': symbol,
                        'security_id': row.get('SEM_SMST_SECURITY_ID', ''),
                        'exchange': row.get('SEM_EXM_EXCH_ID', ''),
                        'segment': row.get('SEM_SEGMENT', '')
                    })
        
        # Display unique indices
        seen = set()
        unique_indices = []
        for idx in indices:
            if idx['symbol'] not in seen:
                seen.add(idx['symbol'])
                unique_indices.append(idx)
        
        print("\n✅ Found Index Instruments:")
        print("-" * 60)
        for idx in unique_indices[:20]:  # Show first 20
            print(f"   Symbol: {idx['symbol']}")
            print(f"   Security ID: {idx['security_id']}")
            print(f"   Exchange: {idx['exchange']}")
            print("-" * 40)
            
    else:
        print(f"❌ Failed to download: {response.status_code}")
        
except Exception as e:
    print(f"❌ Error: {e}")

print("\n" + "="*60)