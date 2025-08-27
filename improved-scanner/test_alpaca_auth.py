#!/usr/bin/env python3
"""Test Alpaca API with provided credentials"""

import os
import asyncio
import aiohttp
import json
from datetime import datetime
import pytz

# Your Alpaca API credentials
ALPACA_API_KEY = 'PKJ4TQUIY00QXEL2I7UL'
ALPACA_SECRET_KEY = 'yYRAeXgLSbaenXsfay6jgpwB9Mh52rhhrSoyiswv'
ALPACA_BASE_URL = 'https://data.alpaca.markets/v2'

async def test_alpaca_auth():
    """Test if credentials work"""
    headers = {
        'APCA-API-KEY-ID': ALPACA_API_KEY,
        'APCA-API-SECRET-KEY': ALPACA_SECRET_KEY
    }
    
    est = pytz.timezone('US/Eastern')
    now = datetime.now(est)
    print(f"Testing Alpaca authentication at {now.strftime('%H:%M:%S ET')}")
    print("-" * 50)
    
    async with aiohttp.ClientSession() as session:
        # Test with a simple quote request
        url = f"{ALPACA_BASE_URL}/stocks/snapshots"
        params = {
            'symbols': 'AAPL,NVDA,TSLA',
            'feed': 'sip'  # Try SIP feed first
        }
        
        async with session.get(url, headers=headers, params=params) as response:
            print(f"Status: {response.status}")
            if response.status == 200:
                data = await response.json()
                print("✅ Authentication successful!")
                
                for symbol, snapshot in data.items():
                    if symbol == 'meta':
                        continue
                    
                    latest_trade = snapshot.get('latestTrade', {})
                    prev_daily = snapshot.get('prevDailyBar', {})
                    minute_bar = snapshot.get('minuteBar', {})
                    
                    if latest_trade and prev_daily:
                        current_price = latest_trade.get('p', 0)
                        prev_close = prev_daily.get('c', 0)
                        
                        if prev_close > 0:
                            gap_percent = ((current_price - prev_close) / prev_close) * 100
                            
                            print(f"\n{symbol}:")
                            print(f"  Previous Close: ${prev_close:.2f}")
                            print(f"  Current Price:  ${current_price:.2f}")
                            print(f"  Gap: {gap_percent:+.2f}%")
                            
                            # Check if we have pre-market data
                            trade_time = latest_trade.get('t', '')
                            if trade_time:
                                print(f"  Last Trade Time: {trade_time}")
                            
                            if minute_bar:
                                print(f"  Minute Bar Volume: {minute_bar.get('v', 0):,.0f}")
            else:
                error = await response.text()
                print(f"❌ Authentication failed: {error}")
                
                # Try IEX feed as fallback
                print("\nTrying IEX feed...")
                params['feed'] = 'iex'
                async with session.get(url, headers=headers, params=params) as response2:
                    print(f"IEX Status: {response2.status}")
                    if response2.status == 200:
                        print("✅ IEX feed works!")

if __name__ == "__main__":
    asyncio.run(test_alpaca_auth())