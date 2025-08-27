#!/usr/bin/env python3
"""Simple test of Alpaca scanner"""

import asyncio
import aiohttp
from datetime import datetime
import pytz

ALPACA_API_KEY = 'PKJ4TQUIY00QXEL2I7UL'
ALPACA_SECRET_KEY = 'yYRAeXgLSbaenXsfay6jgpwB9Mh52rhhrSoyiswv'

async def test_scan():
    """Test basic Alpaca scanning"""
    headers = {
        'APCA-API-KEY-ID': ALPACA_API_KEY,
        'APCA-API-SECRET-KEY': ALPACA_SECRET_KEY
    }
    
    est = pytz.timezone('US/Eastern')
    now = datetime.now(est)
    print(f"Scanning at {now.strftime('%H:%M:%S ET')}")
    
    # Get a limited number of snapshots
    url = "https://data.alpaca.markets/v2/stocks/snapshots"
    
    # Test with specific symbols first
    test_symbols = ['AAPL', 'NVDA', 'TSLA', 'AMD', 'META', 'PLTR', 'SOFI', 'RIVN', 
                   'LCID', 'NIO', 'COIN', 'MARA', 'RIOT', 'SQ', 'ROKU']
    
    params = {
        'symbols': ','.join(test_symbols),
        'feed': 'iex'
    }
    
    async with aiohttp.ClientSession() as session:
        async with session.get(url, headers=headers, params=params) as response:
            print(f"Status: {response.status}")
            
            if response.status == 200:
                data = await response.json()
                
                gappers = []
                for symbol, snapshot in data.items():
                    if symbol == 'meta':
                        continue
                    
                    latest_trade = snapshot.get('latestTrade', {})
                    prev_daily = snapshot.get('prevDailyBar', {})
                    minute_bar = snapshot.get('minuteBar', {})
                    
                    if latest_trade and prev_daily:
                        current_price = latest_trade.get('p', 0)
                        prev_close = prev_daily.get('c', 0)
                        
                        # Get volume
                        volume = minute_bar.get('v', 0) if minute_bar else 0
                        
                        if prev_close > 0 and current_price > 0:
                            gap_percent = ((current_price - prev_close) / prev_close) * 100
                            
                            # Check for significant gaps
                            if abs(gap_percent) >= 5 and 2 <= current_price <= 20:
                                gappers.append({
                                    'symbol': symbol,
                                    'gap': gap_percent,
                                    'price': current_price,
                                    'prev_close': prev_close,
                                    'volume': volume
                                })
                
                # Sort by gap
                gappers.sort(key=lambda x: abs(x['gap']), reverse=True)
                
                print(f"\nFound {len(gappers)} gappers (5%+ move, $2-$20):")
                for g in gappers:
                    direction = "📈" if g['gap'] > 0 else "📉"
                    print(f"{direction} {g['symbol']:6s}: {g['gap']:+6.2f}% (${g['prev_close']:.2f} -> ${g['price']:.2f}) Vol: {g['volume']:,}")
            else:
                error = await response.text()
                print(f"Error: {error}")

if __name__ == "__main__":
    asyncio.run(test_scan())