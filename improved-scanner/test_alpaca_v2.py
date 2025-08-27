#!/usr/bin/env python3
"""Test Alpaca API with proper authentication"""

import os
import asyncio
import aiohttp
import json
from datetime import datetime
import pytz

async def test_alpaca_no_auth():
    """Test if Alpaca has any public endpoints"""
    
    est = pytz.timezone('US/Eastern')
    now = datetime.now(est)
    print(f"Testing Alpaca public endpoints at {now.strftime('%H:%M:%S ET')}")
    print("-" * 50)
    
    async with aiohttp.ClientSession() as session:
        # Try market status endpoint (might be public)
        url = "https://api.alpaca.markets/v2/clock"
        
        async with session.get(url) as response:
            print(f"Clock endpoint status: {response.status}")
            if response.status == 200:
                data = await response.json()
                print(f"Market is open: {data.get('is_open')}")
                print(f"Next open: {data.get('next_open')}")
                print(f"Next close: {data.get('next_close')}")
            else:
                print("Requires authentication")

async def test_finnhub():
    """Test Finnhub as an alternative"""
    
    # Finnhub free API key
    api_key = 'csqj1s1r01qvs5ktfr00csqj1s1r01qvs5ktfr0g'
    
    print("\n\nTesting Finnhub API")
    print("-" * 50)
    
    async with aiohttp.ClientSession() as session:
        # Get quote for a stock
        symbols = ['AAPL', 'NVDA', 'TSLA', 'AMD']
        
        for symbol in symbols:
            url = f"https://finnhub.io/api/v1/quote"
            params = {
                'symbol': symbol,
                'token': api_key
            }
            
            async with session.get(url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    current = data.get('c', 0)
                    prev_close = data.get('pc', 0)
                    
                    if prev_close > 0:
                        gap = ((current - prev_close) / prev_close) * 100
                        print(f"\n{symbol}:")
                        print(f"  Current: ${current:.2f}")
                        print(f"  Prev Close: ${prev_close:.2f}")
                        print(f"  Gap: {gap:+.2f}%")
                        print(f"  Volume: {data.get('v', 0):,.0f}")
                
            await asyncio.sleep(0.5)  # Rate limiting

async def test_yahoo_finance():
    """Test Yahoo Finance (unofficial but free)"""
    
    print("\n\nTesting Yahoo Finance")
    print("-" * 50)
    
    async with aiohttp.ClientSession() as session:
        symbols = ['AAPL', 'NVDA', 'TSLA']
        
        for symbol in symbols:
            # Yahoo Finance API (unofficial)
            url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
            params = {
                'includePrePost': 'true',
                'interval': '1m',
                'range': '1d'
            }
            
            async with session.get(url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    result = data.get('chart', {}).get('result', [{}])[0]
                    meta = result.get('meta', {})
                    
                    regular_price = meta.get('regularMarketPrice', 0)
                    prev_close = meta.get('previousClose', 0)
                    pre_market = meta.get('preMarketPrice', 0)
                    
                    if prev_close > 0:
                        if pre_market > 0:
                            gap = ((pre_market - prev_close) / prev_close) * 100
                            print(f"\n{symbol} (Pre-market):")
                            print(f"  Pre-market: ${pre_market:.2f}")
                        else:
                            gap = ((regular_price - prev_close) / prev_close) * 100
                            print(f"\n{symbol} (Regular):")
                            print(f"  Current: ${regular_price:.2f}")
                        
                        print(f"  Prev Close: ${prev_close:.2f}")
                        print(f"  Gap: {gap:+.2f}%")

if __name__ == "__main__":
    print("Testing Free Data Providers for Pre-market")
    print("=" * 50)
    asyncio.run(test_alpaca_no_auth())
    asyncio.run(test_finnhub())
    asyncio.run(test_yahoo_finance())