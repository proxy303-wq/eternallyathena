"""
Quick script to update Dhan access token
"""
import os
from dotenv import load_dotenv
load_dotenv()

print("="*60)
print("🔑 UPDATE DHAN ACCESS TOKEN")
print("="*60)

print("\n📋 Current .env settings:")
print(f"   CLIENT_ID: {os.environ.get('DHAN_CLIENT_ID', 'NOT SET')}")
print(f"   ACCESS_TOKEN: {os.environ.get('DHAN_ACCESS_TOKEN', 'NOT SET')[:10]}...")

print("\n📝 Steps to update:")
print("1. Go to: https://developer.dhanhq.co/")
print("2. Log in with your Dhan account")
print("3. Go to Access Token section")
print("4. Generate a new token")
print("5. Copy the token")

new_token = input("\n📌 Paste your new access token: ").strip()

if new_token:
    # Update .env file
    with open('.env', 'r') as f:
        lines = f.readlines()
    
    with open('.env', 'w') as f:
        for line in lines:
            if line.startswith('DHAN_ACCESS_TOKEN='):
                f.write(f'DHAN_ACCESS_TOKEN={new_token}\n')
            else:
                f.write(line)
    
    print("\n✅ Token updated in .env file!")
    print("ℹ️ Restart your bot for changes to take effect.")
else:
    print("\n❌ No token provided. Update cancelled.")