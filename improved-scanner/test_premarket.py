#!/usr/bin/env python3
"""Test what data Polygon has available during premarket"""

import os
import asyncio
import aiohttp
import json
from datetime import datetime, timedelta
import pytz

os.environ['POLYGON_API_KEY'] = 'L9LXhpfjjRZKpWA_y6CIy_f0cpjvfuT3'

async def test_ticker_details(symbol='AAPL'):
    """Test different Polygon endpoints for a specific ticker"""
    api_key = os.environ['POLYGON_API_KEY']
    est = pytz.timezone('US/Eastern')
    now = datetime.now(est)
    
    print(f"Testing {symbol} at {now.strftime('%H:%M:%S ET')}")
    print("-" * 50)
    
    async with aiohttp.ClientSession() as session:
        # 1. Snapshot endpoint
        print("\n1. Snapshot endpoint:")
        url = f"https://api.polygon.io/v2/snapshot/locale/us/markets/stocks/tickers/{symbol}"
        async with session.get(url, params={"apiKey": api_key}) as response:
            if response.status == 200:
                data = await response.json()
                ticker = data.get('ticker', {})
                print(f"  Day: {ticker.get('day', {})}")
                print(f"  PrevDay: {ticker.get('prevDay', {})}")
                print(f"  Updated: {ticker.get('updated', 'N/A')}")
            else:
                print(f"  Error: {response.status}")
        
        # 2. Last quote endpoint
        print("\n2. Last quote endpoint:")
        url = f"https://api.polygon.io/v2/last/nbbo/{symbol}"
        async with session.get(url, params={"apiKey": api_key}) as response:
            if response.status == 200:
                data = await response.json()
                results = data.get('results', {})
                print(f"  Bid: ${results.get('P', 0):.2f}")
                print(f"  Ask: ${results.get('p', 0):.2f}")
                print(f"  Time: {results.get('t', 'N/A')}")
            else:
                print(f"  Error: {response.status}")
        
        # 3. Previous close endpoint
        print("\n3. Previous close endpoint:")
        url = f"https://api.polygon.io/v2/aggs/ticker/{symbol}/prev"
        async with session.get(url, params={"apiKey": api_key}) as response:
            if response.status == 200:
                data = await response.json()
                results = data.get('results', [])
                if results:
                    prev = results[0]
                    print(f"  Close: ${prev.get('c', 0):.2f}")
                    print(f"  Volume: {prev.get('v', 0):,}")
                    print(f"  Date: {datetime.fromtimestamp(prev.get('t', 0)/1000).strftime('%Y-%m-%d')}")
            else:
                print(f"  Error: {response.status}")
        
        # 4. Today's aggregates (if available)
        print("\n4. Today's aggregates:")
        today = now.strftime('%Y-%m-%d')
        url = f"https://api.polygon.io/v2/aggs/ticker/{symbol}/range/1/minute/{today}/{today}"
        async with session.get(url, params={"apiKey": api_key}) as response:
            if response.status == 200:
                data = await response.json()
                results = data.get('results', [])
                if results:
                    print(f"  Found {len(results)} minute bars")
                    latest = results[-1]
                    print(f"  Latest price: ${latest.get('c', 0):.2f}")
                    print(f"  Latest time: {datetime.fromtimestamp(latest.get('t', 0)/1000).strftime('%H:%M:%S')}")
                else:
                    print(f"  No data for today yet")
            else:
                print(f"  Error: {response.status}")

async def test_gainers():
    """Check if gainers endpoint works"""
    api_key = os.environ['POLYGON_API_KEY']
    
    print("\n5. Gainers endpoint:")
    url = "https://api.polygon.io/v2/snapshot/locale/us/markets/stocks/gainers"
    
    async with aiohttp.ClientSession() as session:
        async with session.get(url, params={"apiKey": api_key}) as response:
            if response.status == 200:
                data = await response.json()
                tickers = data.get('tickers', [])
                print(f"  Found {len(tickers)} gainers")
                for t in tickers[:3]:
                    ticker = t['ticker']
                    day = t.get('day', {})
                    prev = t.get('prevDay', {})
                    if day and prev and prev.get('c', 0) > 0:
                        change = ((day.get('c', 0) - prev.get('c', 0)) / prev.get('c', 0)) * 100
                        print(f"    {ticker}: {change:.1f}%")
            else:
                print(f"  Error: {response.status}")

if __name__ == "__main__":
    print("Testing Polygon Pre-market Data Availability")
    print("=" * 50)
    
    asyncio.run(test_ticker_details('AAPL'))
    asyncio.run(test_ticker_details('NVDA'))
    asyncio.run(test_gainers())