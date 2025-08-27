#!/usr/bin/env python3
"""Test Polygon's batch capabilities"""

import asyncio
import aiohttp
import time
from datetime import datetime
import pytz

POLYGON_API_KEY = 'L9LXhpfjjRZKpWA_y6CIy_f0cpjvfuT3'

async def test_snapshot_all():
    """Test getting ALL tickers snapshot"""
    print("Testing Polygon Snapshot for ALL tickers")
    print("-" * 60)
    
    url = "https://api.polygon.io/v2/snapshot/locale/us/markets/stocks/tickers"
    params = {"apiKey": POLYGON_API_KEY}
    
    start = time.time()
    async with aiohttp.ClientSession() as session:
        async with session.get(url, params=params) as response:
            elapsed = time.time() - start
            print(f"Status: {response.status}")
            print(f"Time: {elapsed:.2f}s")
            
            if response.status == 200:
                data = await response.json()
                tickers = data.get('tickers', [])
                print(f"Received: {len(tickers)} tickers")
                
                # Check how many have pre-market data
                with_day_data = sum(1 for t in tickers if t.get('day', {}).get('c', 0) > 0)
                with_updated = sum(1 for t in tickers if t.get('updated', 0) > 0)
                
                print(f"With day data: {with_day_data}")
                print(f"With updates: {with_updated}")
                
                # Sample a few
                print("\nSample tickers:")
                for ticker in tickers[:5]:
                    symbol = ticker['ticker']
                    day = ticker.get('day', {})
                    updated = ticker.get('updated', 0)
                    print(f"  {symbol}: Day=${day.get('c', 0):.2f}, Updated={bool(updated)}")

async def test_batch_quotes():
    """Test batch quote requests"""
    print("\n\nTesting Batch Quotes/Trades")
    print("-" * 60)
    
    # Test with increasing batch sizes
    test_symbols = ['AAPL', 'NVDA', 'TSLA', 'AMD', 'META', 'GOOGL', 'MSFT', 'AMZN', 
                   'SPY', 'QQQ', 'COIN', 'PLTR', 'SOFI', 'NIO', 'RIVN', 'LCID',
                   'MARA', 'RIOT', 'SQ', 'ROKU', 'SNAP', 'UBER', 'LYFT', 'ABNB',
                   'PYPL', 'NFLX', 'DIS', 'BA', 'INTC', 'BABA']  # 30 symbols
    
    # Test snapshot with specific symbols
    print(f"\nTesting snapshot with {len(test_symbols)} symbols:")
    url = "https://api.polygon.io/v2/snapshot/locale/us/markets/stocks/tickers"
    params = {
        "apiKey": POLYGON_API_KEY,
        "tickers": ','.join(test_symbols)
    }
    
    start = time.time()
    async with aiohttp.ClientSession() as session:
        async with session.get(url, params=params) as response:
            elapsed = time.time() - start
            print(f"  Status: {response.status}")
            print(f"  Time: {elapsed:.2f}s")
            
            if response.status == 200:
                data = await response.json()
                tickers = data.get('tickers', [])
                print(f"  Received: {len(tickers)} tickers")

async def test_rate_limits():
    """Test rate limits with concurrent requests"""
    print("\n\nTesting Rate Limits")
    print("-" * 60)
    
    symbols = ['AAPL', 'NVDA', 'TSLA', 'AMD', 'META']
    
    async def get_quote(session, symbol):
        url = f"https://api.polygon.io/v3/quotes/{symbol}"
        params = {"apiKey": POLYGON_API_KEY, "limit": 1}
        try:
            async with session.get(url, params=params) as response:
                return symbol, response.status
        except Exception as e:
            return symbol, f"Error: {e}"
    
    # Test concurrent requests
    print("Testing 5 concurrent requests:")
    async with aiohttp.ClientSession() as session:
        start = time.time()
        results = await asyncio.gather(*[get_quote(session, s) for s in symbols])
        elapsed = time.time() - start
        
        for symbol, status in results:
            print(f"  {symbol}: {status}")
        print(f"  Total time: {elapsed:.2f}s")
    
    # Test rapid sequential requests
    print("\nTesting 10 rapid sequential requests:")
    async with aiohttp.ClientSession() as session:
        start = time.time()
        for i in range(10):
            url = f"https://api.polygon.io/v3/quotes/AAPL"
            params = {"apiKey": POLYGON_API_KEY, "limit": 1}
            async with session.get(url, params=params) as response:
                print(f"  Request {i+1}: {response.status}", end="")
                if response.status == 429:
                    print(" (RATE LIMITED)")
                else:
                    print()
        elapsed = time.time() - start
        print(f"  Total time: {elapsed:.2f}s")

async def test_aggregates_batch():
    """Test getting aggregates for multiple symbols"""
    print("\n\nTesting Aggregates for Multiple Symbols")
    print("-" * 60)
    
    est = pytz.timezone('US/Eastern')
    today = datetime.now(est).strftime('%Y-%m-%d')
    symbols = ['AAPL', 'NVDA', 'TSLA', 'AMD', 'META']
    
    async def get_bars(session, symbol):
        url = f"https://api.polygon.io/v2/aggs/ticker/{symbol}/range/5/minute/{today}/{today}"
        params = {"apiKey": POLYGON_API_KEY}
        start = time.time()
        async with session.get(url, params=params) as response:
            elapsed = time.time() - start
            if response.status == 200:
                data = await response.json()
                bars = data.get('results', [])
                return symbol, len(bars), elapsed
            return symbol, 0, elapsed
    
    async with aiohttp.ClientSession() as session:
        print(f"Getting bars for {len(symbols)} symbols concurrently:")
        results = await asyncio.gather(*[get_bars(session, s) for s in symbols])
        
        for symbol, count, elapsed in results:
            print(f"  {symbol}: {count} bars in {elapsed:.2f}s")

if __name__ == "__main__":
    asyncio.run(test_snapshot_all())
    asyncio.run(test_batch_quotes())
    asyncio.run(test_rate_limits())
    asyncio.run(test_aggregates_batch())