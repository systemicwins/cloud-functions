#!/usr/bin/env python3
"""Test finding gappers using aggregates during premarket"""

import os
import asyncio
import aiohttp
from datetime import datetime, timedelta
import pytz

os.environ['POLYGON_API_KEY'] = 'L9LXhpfjjRZKpWA_y6CIy_f0cpjvfuT3'

async def find_premarket_gappers():
    """Find gappers using snapshot for prev close and aggregates for current price"""
    api_key = os.environ['POLYGON_API_KEY']
    est = pytz.timezone('US/Eastern')
    now = datetime.now(est)
    today = now.strftime('%Y-%m-%d')
    
    print(f"Finding pre-market gappers at {now.strftime('%H:%M:%S ET')}")
    print("-" * 50)
    
    async with aiohttp.ClientSession() as session:
        # Get all tickers snapshot
        url = "https://api.polygon.io/v2/snapshot/locale/us/markets/stocks/tickers"
        async with session.get(url, params={"apiKey": api_key}) as response:
            if response.status != 200:
                print(f"Error getting snapshot: {response.status}")
                return
            
            data = await response.json()
            tickers = data.get('tickers', [])
            print(f"Checking {len(tickers)} tickers...")
            
            gappers = []
            checked = 0
            
            # Check first 100 tickers that have volume
            for ticker_data in tickers:
                ticker = ticker_data['ticker']
                
                # Skip special tickers
                if '.' in ticker or '-' in ticker or len(ticker) > 5:
                    continue
                
                prev_day = ticker_data.get('prevDay', {})
                prev_close = prev_day.get('c', 0)
                
                if prev_close == 0 or prev_close > 20 or prev_close < 2:
                    continue
                
                checked += 1
                if checked > 100:  # Limit for testing
                    break
                
                # Get today's pre-market data
                url = f"https://api.polygon.io/v2/aggs/ticker/{ticker}/range/1/minute/{today}/{today}"
                async with session.get(url, params={"apiKey": api_key, "premarket": "true"}) as resp:
                    if resp.status == 200:
                        agg_data = await resp.json()
                        results = agg_data.get('results', [])
                        
                        if results:
                            # Get latest price from minute bars
                            latest = results[-1]
                            current_price = latest.get('c', 0)
                            volume = sum(r.get('v', 0) for r in results)
                            
                            if current_price > 0:
                                gap_percent = ((current_price - prev_close) / prev_close) * 100
                                
                                if gap_percent >= 10:
                                    gappers.append({
                                        'ticker': ticker,
                                        'gap': gap_percent,
                                        'price': current_price,
                                        'prev_close': prev_close,
                                        'volume': volume
                                    })
                
                # Rate limiting
                await asyncio.sleep(0.1)
            
            print(f"\nFound {len(gappers)} gappers with 10%+ gap:")
            gappers.sort(key=lambda x: x['gap'], reverse=True)
            
            for g in gappers[:10]:
                print(f"  {g['ticker']:6s}: {g['gap']:6.1f}% (${g['prev_close']:.2f} -> ${g['price']:.2f}) Vol: {g['volume']:,}")

if __name__ == "__main__":
    asyncio.run(find_premarket_gappers())