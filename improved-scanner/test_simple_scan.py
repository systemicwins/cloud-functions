#!/usr/bin/env python3
"""Test simple scan locally"""

import asyncio
import aiohttp
import json
from datetime import datetime
import pytz

POLYGON_API_KEY = 'L9LXhpfjjRZKpWA_y6CIy_f0cpjvfuT3'

async def quick_scan():
    """Quick scan for testing"""
    est = pytz.timezone('US/Eastern')
    now = datetime.now(est)
    
    print(f"Quick scan at {now.strftime('%H:%M:%S ET')}")
    
    async with aiohttp.ClientSession() as session:
        # Just check a few known stocks
        symbols = ['NVDA', 'TSLA', 'NIO', 'RIVN', 'MARA']
        today = now.strftime('%Y-%m-%d')
        
        gappers = []
        for symbol in symbols:
            try:
                # Get previous close
                snap_url = f"https://api.polygon.io/v2/snapshot/locale/us/markets/stocks/tickers/{symbol}"
                async with session.get(snap_url, params={"apiKey": POLYGON_API_KEY}) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        prev_close = data.get('ticker', {}).get('prevDay', {}).get('c', 0)
                        
                        # Get current price
                        bars_url = f"https://api.polygon.io/v2/aggs/ticker/{symbol}/range/5/minute/{today}/{today}"
                        async with session.get(bars_url, params={"apiKey": POLYGON_API_KEY}) as resp2:
                            if resp2.status == 200:
                                data2 = await resp2.json()
                                results = data2.get('results', [])
                                if results and prev_close > 0:
                                    current = results[-1].get('c', 0)
                                    gap = ((current - prev_close) / prev_close) * 100
                                    if abs(gap) >= 5:
                                        gappers.append({
                                            'symbol': symbol,
                                            'price': current,
                                            'previous_close': prev_close,
                                            'change_percent': gap
                                        })
            except Exception as e:
                print(f"Error checking {symbol}: {e}")
        
        print(f"Found {len(gappers)} gappers:")
        for g in gappers:
            print(f"  {g['symbol']}: {g['change_percent']:+.2f}%")
        
        return gappers

if __name__ == "__main__":
    result = asyncio.run(quick_scan())
    print(f"\nResult: {json.dumps(result, indent=2)}")