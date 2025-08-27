#!/usr/bin/env python3
"""Test if Polygon tracks specific symbols during premarket"""

import os
import asyncio
import aiohttp
import json
from datetime import datetime
import pytz

# Polygon API key
POLYGON_API_KEY = 'L9LXhpfjjRZKpWA_y6CIy_f0cpjvfuT3'

async def test_polygon_quotes():
    """Test Polygon's quote endpoints during premarket"""
    
    est = pytz.timezone('US/Eastern')
    now = datetime.now(est)
    print(f"Testing Polygon at {now.strftime('%H:%M:%S ET')} (Pre-market)")
    print("-" * 60)
    
    symbols = ['AAPL', 'NVDA', 'TSLA', 'NIO', 'RIVN']
    
    async with aiohttp.ClientSession() as session:
        for symbol in symbols:
            print(f"\n{symbol}:")
            
            # 1. Test snapshot endpoint
            print("  Snapshot:")
            url = f"https://api.polygon.io/v2/snapshot/locale/us/markets/stocks/tickers/{symbol}"
            async with session.get(url, params={"apiKey": POLYGON_API_KEY}) as response:
                if response.status == 200:
                    data = await response.json()
                    ticker = data.get('ticker', {})
                    day = ticker.get('day', {})
                    updated = ticker.get('updated', 0)
                    
                    print(f"    Day close: ${day.get('c', 0):.2f}")
                    print(f"    Updated: {datetime.fromtimestamp(updated/1e9).strftime('%H:%M:%S') if updated else 'Never'}")
            
            # 2. Test last quote (NBBO)
            print("  Last Quote (NBBO):")
            url = f"https://api.polygon.io/v3/quotes/{symbol}"
            async with session.get(url, params={"apiKey": POLYGON_API_KEY, "limit": 1}) as response:
                if response.status == 200:
                    data = await response.json()
                    results = data.get('results', [])
                    if results:
                        quote = results[0]
                        bid = quote.get('bid_price', 0)
                        ask = quote.get('ask_price', 0)
                        timestamp = quote.get('participant_timestamp', 0)
                        
                        print(f"    Bid: ${bid:.2f}, Ask: ${ask:.2f}")
                        print(f"    Time: {datetime.fromtimestamp(timestamp/1e9).strftime('%H:%M:%S') if timestamp else 'N/A'}")
            
            # 3. Test last trade
            print("  Last Trade:")
            url = f"https://api.polygon.io/v3/trades/{symbol}"
            async with session.get(url, params={"apiKey": POLYGON_API_KEY, "limit": 1}) as response:
                if response.status == 200:
                    data = await response.json()
                    results = data.get('results', [])
                    if results:
                        trade = results[0]
                        price = trade.get('price', 0)
                        size = trade.get('size', 0)
                        timestamp = trade.get('participant_timestamp', 0)
                        
                        print(f"    Price: ${price:.2f} x {size} shares")
                        print(f"    Time: {datetime.fromtimestamp(timestamp/1e9).strftime('%H:%M:%S') if timestamp else 'N/A'}")
            
            # 4. Test aggregates (bars) for today
            print("  Today's 1-min bars:")
            today = now.strftime('%Y-%m-%d')
            url = f"https://api.polygon.io/v2/aggs/ticker/{symbol}/range/1/minute/{today}/{today}"
            async with session.get(url, params={"apiKey": POLYGON_API_KEY, "premarket": "true"}) as response:
                if response.status == 200:
                    data = await response.json()
                    results = data.get('results', [])
                    if results:
                        latest = results[-1]
                        print(f"    Found {len(results)} bars")
                        print(f"    Latest: ${latest.get('c', 0):.2f} at {datetime.fromtimestamp(latest.get('t', 0)/1000).strftime('%H:%M')}")
                    else:
                        print(f"    No bars for today yet")
            
            await asyncio.sleep(0.2)  # Rate limiting

if __name__ == "__main__":
    asyncio.run(test_polygon_quotes())