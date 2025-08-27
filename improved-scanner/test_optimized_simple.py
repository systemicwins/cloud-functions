#!/usr/bin/env python3
"""Simple test of optimized scanner logic"""

import asyncio
import aiohttp
import time
from datetime import datetime
import pytz

POLYGON_API_KEY = 'L9LXhpfjjRZKpWA_y6CIy_f0cpjvfuT3'

async def test_scan():
    """Test the optimized scanning approach"""
    est = pytz.timezone('US/Eastern')
    now = datetime.now(est)
    today = now.strftime('%Y-%m-%d')
    
    print(f"Testing at {now.strftime('%H:%M:%S ET')}")
    print("-" * 60)
    
    async with aiohttp.ClientSession() as session:
        # Step 1: Get ALL snapshots
        print("Step 1: Getting all snapshots...")
        start = time.time()
        
        url = "https://api.polygon.io/v2/snapshot/locale/us/markets/stocks/tickers"
        params = {"apiKey": POLYGON_API_KEY}
        
        async with session.get(url, params=params) as response:
            if response.status != 200:
                print(f"Error: {response.status}")
                return
            
            data = await response.json()
            all_tickers = data.get('tickers', [])
        
        print(f"  Got {len(all_tickers)} tickers in {time.time()-start:.2f}s")
        
        # Step 2: Filter active tickers
        print("\nStep 2: Filtering active tickers...")
        active_tickers = []
        
        for ticker_data in all_tickers:
            symbol = ticker_data['ticker']
            
            # Skip special tickers
            if '.' in symbol or '-' in symbol or len(symbol) > 5:
                continue
            
            # Must have update
            if not ticker_data.get('updated'):
                continue
            
            prev_day = ticker_data.get('prevDay', {})
            prev_close = prev_day.get('c', 0)
            
            # Price range filter
            if 2 <= prev_close <= 20:
                active_tickers.append({
                    'symbol': symbol,
                    'prev_close': prev_close,
                    'prev_volume': prev_day.get('v', 0)
                })
        
        print(f"  Found {len(active_tickers)} active tickers in range")
        
        # Step 3: Get prices for a sample (not all to save time)
        print("\nStep 3: Getting pre-market prices for sample...")
        sample = active_tickers[:10]  # Just test with 10
        
        async def get_price(ticker):
            symbol = ticker['symbol']
            url = f"https://api.polygon.io/v2/aggs/ticker/{symbol}/range/5/minute/{today}/{today}"
            params = {"apiKey": POLYGON_API_KEY}
            
            try:
                async with session.get(url, params=params, timeout=5) as response:
                    if response.status == 200:
                        data = await response.json()
                        results = data.get('results', [])
                        
                        if results:
                            latest = results[-1]
                            current = latest.get('c', 0)
                            volume = sum(r.get('v', 0) for r in results)
                            
                            if current > 0:
                                gap = ((current - ticker['prev_close']) / ticker['prev_close']) * 100
                                return {
                                    'symbol': symbol,
                                    'price': current,
                                    'prev_close': ticker['prev_close'],
                                    'gap': gap,
                                    'volume': volume
                                }
            except:
                pass
            return None
        
        start = time.time()
        results = await asyncio.gather(*[get_price(t) for t in sample])
        elapsed = time.time() - start
        
        print(f"  Got prices for {len(sample)} stocks in {elapsed:.2f}s")
        
        # Show gappers
        gappers = [r for r in results if r and abs(r['gap']) >= 5]
        print(f"\nFound {len(gappers)} gappers (5%+ move):")
        
        for g in sorted(gappers, key=lambda x: abs(x['gap']), reverse=True):
            if g:
                direction = "📈" if g['gap'] > 0 else "📉"
                print(f"  {direction} {g['symbol']:6s}: {g['gap']:+6.2f}% (${g['prev_close']:.2f} -> ${g['price']:.2f}) Vol: {g['volume']:,}")

if __name__ == "__main__":
    asyncio.run(test_scan())