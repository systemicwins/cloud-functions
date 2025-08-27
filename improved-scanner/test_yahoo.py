#!/usr/bin/env python3
"""Test Yahoo Finance for pre-market data"""

import asyncio
import aiohttp
import json
from datetime import datetime
import pytz

async def get_yahoo_screener():
    """Get pre-market movers from Yahoo Finance screener"""
    
    est = pytz.timezone('US/Eastern')
    now = datetime.now(est)
    print(f"Yahoo Finance Pre-market Screener at {now.strftime('%H:%M:%S ET')}")
    print("-" * 50)
    
    async with aiohttp.ClientSession() as session:
        # Yahoo's pre-market gainers endpoint
        url = "https://query1.finance.yahoo.com/v1/finance/screener/predefined/ec"
        params = {
            'scrIds': 'day_gainers',
            'count': 25,
            'includePrePost': 'true'
        }
        
        headers = {
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36'
        }
        
        async with session.get(url, params=params, headers=headers) as response:
            print(f"Screener status: {response.status}")
            if response.status == 200:
                data = await response.json()
                quotes = data.get('finance', {}).get('result', [{}])[0].get('quotes', [])
                
                print(f"Found {len(quotes)} movers")
                
                gappers = []
                for quote in quotes[:20]:
                    symbol = quote.get('symbol')
                    price = quote.get('regularMarketPrice', 0)
                    prev_close = quote.get('regularMarketPreviousClose', 0)
                    pre_market = quote.get('preMarketPrice', 0)
                    
                    # Use pre-market price if available
                    current = pre_market if pre_market > 0 else price
                    
                    if prev_close > 0 and current > 0:
                        gap = ((current - prev_close) / prev_close) * 100
                        
                        if abs(gap) >= 5 and 2 <= current <= 20:
                            gappers.append({
                                'symbol': symbol,
                                'price': current,
                                'prev_close': prev_close,
                                'gap': gap,
                                'is_premarket': pre_market > 0
                            })
                
                gappers.sort(key=lambda x: abs(x['gap']), reverse=True)
                
                print(f"\nTop Pre-market Gappers (5%+ move, $2-$20):\n")
                for g in gappers[:10]:
                    pm = "🌅" if g['is_premarket'] else "📊"
                    direction = "📈" if g['gap'] > 0 else "📉"
                    print(f"{pm} {direction} {g['symbol']:6s}: {g['gap']:+6.2f}% (${g['prev_close']:.2f} -> ${g['price']:.2f})")

async def get_yahoo_quotes(symbols):
    """Get detailed quotes for specific symbols"""
    
    print("\n\nDetailed Quotes")
    print("-" * 50)
    
    async with aiohttp.ClientSession() as session:
        # Batch request for multiple symbols
        symbols_str = ','.join(symbols)
        url = f"https://query1.finance.yahoo.com/v7/finance/quote"
        params = {
            'symbols': symbols_str,
            'includePrePost': 'true',
            'fields': 'symbol,regularMarketPrice,regularMarketPreviousClose,preMarketPrice,preMarketChangePercent,regularMarketVolume'
        }
        
        headers = {
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36'
        }
        
        async with session.get(url, params=params, headers=headers) as response:
            if response.status == 200:
                data = await response.json()
                quotes = data.get('quoteResponse', {}).get('result', [])
                
                for quote in quotes:
                    symbol = quote.get('symbol')
                    price = quote.get('regularMarketPrice', 0)
                    prev_close = quote.get('regularMarketPreviousClose', 0)
                    pre_market = quote.get('preMarketPrice', 0)
                    pre_change = quote.get('preMarketChangePercent', 0)
                    volume = quote.get('regularMarketVolume', 0)
                    
                    print(f"\n{symbol}:")
                    print(f"  Previous Close: ${prev_close:.2f}")
                    if pre_market > 0:
                        print(f"  Pre-market: ${pre_market:.2f} ({pre_change:+.2f}%)")
                    else:
                        print(f"  Current: ${price:.2f}")
                    print(f"  Volume: {volume:,.0f}")

if __name__ == "__main__":
    print("Testing Yahoo Finance for Pre-market Data")
    print("=" * 50 + "\n")
    
    # Test screener
    asyncio.run(get_yahoo_screener())
    
    # Test specific symbols
    test_symbols = ['AAPL', 'NVDA', 'TSLA', 'AMD', 'SPY']
    asyncio.run(get_yahoo_quotes(test_symbols))