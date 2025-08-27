#!/usr/bin/env python3
"""Check current market data"""

import asyncio
import aiohttp
from datetime import datetime
import pytz

POLYGON_API_KEY = 'L9LXhpfjjRZKpWA_y6CIy_f0cpjvfuT3'

async def check_stocks():
    est = pytz.timezone('US/Eastern')
    now = datetime.now(est)
    today = now.strftime('%Y-%m-%d')
    
    symbols = ['NVDA', 'TSLA', 'NIO', 'RIVN', 'MARA']
    
    async with aiohttp.ClientSession() as session:
        for symbol in symbols:
            # Get snapshot
            url = f"https://api.polygon.io/v2/snapshot/locale/us/markets/stocks/tickers/{symbol}"
            async with session.get(url, params={"apiKey": POLYGON_API_KEY}) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    prev_close = data.get('ticker', {}).get('prevDay', {}).get('c', 0)
                    
                    # Get current bars
                    bars_url = f"https://api.polygon.io/v2/aggs/ticker/{symbol}/range/1/minute/{today}/{today}"
                    async with session.get(bars_url, params={"apiKey": POLYGON_API_KEY}) as resp2:
                        if resp2.status == 200:
                            bars_data = await resp2.json()
                            results = bars_data.get('results', [])
                            
                            if results and prev_close > 0:
                                latest = results[-1]
                                current = latest.get('c', 0)
                                volume = sum(r.get('v', 0) for r in results)
                                gap = ((current - prev_close) / prev_close) * 100
                                
                                print(f"{symbol}: ${current:.2f} ({gap:+.2f}%) Vol: {volume:,} | Prev: ${prev_close:.2f}")
                            else:
                                print(f"{symbol}: No pre-market data")

if __name__ == "__main__":
    asyncio.run(check_stocks())