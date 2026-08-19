"""
Test Dhan API - Option Chain Access (ALL VARIATIONS)
"""
import os
from dotenv import load_dotenv
load_dotenv()

try:
    from dhanhq import DhanContext, dhanhq
except Exception as e:
    print(f"❌ dhanhq not available: {e}")
    exit()

CLIENT_ID = os.environ.get('DHAN_CLIENT_ID', '')
ACCESS_TOKEN = os.environ.get('DHAN_ACCESS_TOKEN', '')

if not CLIENT_ID or not ACCESS_TOKEN:
    print("❌ CLIENT_ID or ACCESS_TOKEN not found in .env")
    exit()

print("="*60)
print("🔍 DHAN API - OPTION CHAIN TEST (ALL VARIATIONS)")
print("="*60)

try:
    dhan = dhanhq(DhanContext(CLIENT_ID, ACCESS_TOKEN))
    print("✅ Dhan connected")
    
    # Try different exchange segments
    segments = ["NSE", "NSE_FNO", "IDX_I", "NSE_FNO"]
    security_ids = [26000, 13]  # NIFTY security IDs
    
    for seg in segments:
        for sec_id in security_ids:
            print(f"\n📅 Trying: under_security_id={sec_id}, under_exchange_segment='{seg}'")
            try:
                response = dhan.expiry_list(
                    under_security_id=sec_id,
                    under_exchange_segment=seg
                )
                if response and response.get('data'):
                    print(f"   ✅ SUCCESS! Found expiries: {response['data']}")
                    break
                else:
                    print(f"   ⚠️ No data for this combination")
            except Exception as e:
                print(f"   ❌ Error: {e}")
        else:
            continue
        break
    else:
        print("\n❌ All combinations failed")
        
    # If none worked, try using the direct API method
    print("\n🔸 Trying alternative: using underlying_security_id with NSE_FNO")
    try:
        response = dhan.expiry_list(
            under_security_id=26000,
            under_exchange_segment="NSE_FNO"
        )
        print(f"Response: {response}")
    except Exception as e:
        print(f"Error: {e}")
        
    # Try with the security_id as string
    print("\n🔸 Trying with security_id as string")
    try:
        response = dhan.expiry_list(
            under_security_id="26000",
            under_exchange_segment="NSE_FNO"
        )
        print(f"Response: {response}")
    except Exception as e:
        print(f"Error: {e}")

except Exception as e:
    print(f"❌ Connection error: {e}")

print("\n" + "="*60)