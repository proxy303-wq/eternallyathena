
"""
Check Dhan SDK Methods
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

dhan = dhanhq(DhanContext(CLIENT_ID, ACCESS_TOKEN))

print("="*60)
print("🔍 DHAN SDK - AVAILABLE METHODS")
print("="*60)

# Find all methods
all_methods = [m for m in dir(dhan) if not m.startswith('_')]
print(f"\n📋 All methods ({len(all_methods)}):")
for m in sorted(all_methods):
    print(f"   - {m}")

# Specifically look for expiry and option methods
print("\n📅 Expiry/Options related methods:")
for m in sorted(all_methods):
    if 'expiry' in m.lower() or 'option' in m.lower() or 'chain' in m.lower():
        print(f"   ✅ {m}")

print("\n" + "="*60)