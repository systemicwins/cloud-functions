#!/usr/bin/env python3
"""Test the scanner locally to debug"""

import os
import asyncio
import aiohttp
import json
from datetime import datetime
import pytz

# Set API keys
os.environ['POLYGON_API_KEY'] = 'L9LXhpfjjRZKpWA_y6CIy_f0cpjvfuT3'
os.environ['FMP_API_KEY'] = 'BiNbCLiPPz7LmMkDuMAfB6Bdj0AJTMxO'

async def test_polygon():
    """Test Polygon API directly"""
    api_key = os.environ['POLYGON_API_KEY']
    url = "https://api.polygon.io/v2/snapshot/locale/us/markets/stocks/tickers"
    params = {"apiKey": api_key}
    
    async with aiohttp.ClientSession() as session:
        async with session.get(url, params=params) as response:
            print(f"Polygon Status: {response.status}")
            if response.status == 200:
                data = await response.json()
                tickers = data.get('tickers', [])
                print(f"Total tickers: {len(tickers)}")
                
                # Check for gappers
                gappers = []
                for ticker_data in tickers[:100]:  # Check first 100
                    ticker = ticker_data['ticker']
                    day = ticker_data.get('day', {})
                    prev_day = ticker_data.get('prevDay', {})
                    
                    if day and prev_day:
                        current_price = day.get('c', 0)
                        prev_close = prev_day.get('c', 0)
                        
                        if prev_close > 0:
                            gap_percent = ((current_price - prev_close) / prev_close) * 100
                            if gap_percent >= 10:
                                gappers.append({
                                    'ticker': ticker,
                                    'gap': gap_percent,
                                    'price': current_price,
                                    'prev_close': prev_close
                                })
                
                print(f"\nFound {len(gappers)} gappers (10%+ gap) in first 100 stocks")
                for g in gappers[:5]:
                    print(f"  {g['ticker']}: {g['gap']:.1f}% (${g['prev_close']:.2f} -> ${g['price']:.2f})")
                    
                # Check time of day data
                if tickers:
                    sample = tickers[0]
                    print(f"\nSample ticker: {sample['ticker']}")
                    print(f"  Day data: {sample.get('day', {})}")
                    print(f"  Updated: {sample.get('updated', 'N/A')}")
                    
            else:
                error_text = await response.text()
                print(f"Error: {error_text}")

async def test_market_hours():
    """Check current market status"""
    est = pytz.timezone('US/Eastern')
    now = datetime.now(est)
    print(f"\nCurrent time ET: {now.strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Day of week: {now.strftime('%A')}")
    
    current_hour = now.hour
    current_minute = now.minute
    current_time = current_hour * 100 + current_minute
    
    if current_time >= 700 and current_time < 930:
        print("Scanner should be ACTIVE (7:00 AM - 9:30 AM ET)")
    else:
        print("Scanner should be INACTIVE")

if __name__ == "__main__":
    print("Testing Improved Scanner")
    print("=" * 50)
    
    asyncio.run(test_market_hours())
    print("\nTesting Polygon API...")
    asyncio.run(test_polygon())