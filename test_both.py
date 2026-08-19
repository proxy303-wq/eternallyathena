from bot import AthenaBot
from config import INSTRUMENTS, MIN_SIGNAL_SCORE, MIN_CONFIDENCE, MIN_QUALITY_SCORE
import pandas as pd

bot = AthenaBot()

print("="*60)
print("CHECKING BOTH INSTRUMENTS")
print("="*60)

for instrument in ["NIFTY", "BANKNIFTY"]:
    print(f"\n📊 {instrument}:")
    config = INSTRUMENTS.get(instrument)
    
    if not config:
        print("   NOT FOUND in config")
        continue
    
    if not config.get("enabled", False):
        print("   ❌ DISABLED in config")
        continue
    
    print(f"   Security ID: {config['security_id']}")
    print(f"   Lot Size: {config['lot_size']}")
    
    # Get data
    df = bot.get_instrument_data(config)
    if df.empty:
        print("   ❌ No data available")
        continue
    
    print(f"   ✅ Data: {len(df)} rows")
    
    # Analyze market
    market = bot.analyze_market(df, instrument)
    if market:
        print(f"   Price: {market['price']:.2f}")
        print(f"   Direction: {market['direction']}")
        print(f"   Score: {market['score']}")
        print(f"   Confidence: {market['confidence']:.2f}")
        print(f"   Quality Score: {market['quality_score']}")
        
        # Check if it would pass filters
        print(f"\n   Filter Status:")
        print(f"   - Score >= {MIN_SIGNAL_SCORE}: {'✅ PASS' if market['score'] >= MIN_SIGNAL_SCORE else '❌ FAIL'}")
        print(f"   - Confidence >= {MIN_CONFIDENCE}: {'✅ PASS' if market['confidence'] >= MIN_CONFIDENCE else '❌ FAIL'}")
        print(f"   - Quality Score >= {MIN_QUALITY_SCORE}: {'✅ PASS' if market['quality_score'] >= MIN_QUALITY_SCORE else '❌ FAIL'}")
        
        # Overall status
        all_pass = (
            market['score'] >= MIN_SIGNAL_SCORE and
            market['confidence'] >= MIN_CONFIDENCE and
            market['quality_score'] >= MIN_QUALITY_SCORE
        )
        print(f"\n   📈 Overall: {'✅ READY TO TRADE' if all_pass else '⏳ WAITING'}")
