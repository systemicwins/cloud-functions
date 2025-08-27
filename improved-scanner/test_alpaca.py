#!/usr/bin/env python3
"""Test Alpaca API for pre-market data"""

import os
import asyncio
import aiohttp
import json
from datetime import datetime
import pytz

# Alpaca API credentials (paper trading)
ALPACA_API_KEY = 'PKGJV91Q6Q3LBR4HQZTW'
ALPACA_SECRET_KEY = 'CwzsKY6j1b5z7PSQ8PcAQxQvdOJCCOvWMgFdKxP5'
ALPACA_BASE_URL = 'https://data.alpaca.markets/v2'

async def test_alpaca_snapshots():
    """Test Alpaca's snapshot API during pre-market"""
    headers = {
        'APCA-API-KEY-ID': ALPACA_API_KEY,
        'APCA-API-SECRET-KEY': ALPACA_SECRET_KEY
    }
    
    est = pytz.timezone('US/Eastern')
    now = datetime.now(est)
    print(f"Testing Alpaca at {now.strftime('%H:%M:%S ET')}")
    print("-" * 50)
    
    async with aiohttp.ClientSession() as session:
        # Get snapshots for all stocks
        url = f"{ALPACA_BASE_URL}/stocks/snapshots"
        params = {
            'symbols': 'AAPL,NVDA,TSLA,AMD,META,AMZN,GOOGL,MSFT,SPY,QQQ',
            'feed': 'iex'  # Use IEX feed (free)
        }
        
        async with session.get(url, headers=headers, params=params) as response:
            print(f"Status: {response.status}")
            if response.status == 200:
                data = await response.json()
                
                for symbol, snapshot in data.items():
                    if symbol == 'meta':  # Skip metadata
                        continue
                    
                    latest_trade = snapshot.get('latestTrade', {})
                    prev_daily = snapshot.get('prevDailyBar', {})
                    daily_bar = snapshot.get('dailyBar', {})
                    minute_bar = snapshot.get('minuteBar', {})
                    
                    if latest_trade and prev_daily:
                        current_price = latest_trade.get('p', 0)
                        prev_close = prev_daily.get('c', 0)
                        
                        if prev_close > 0:
                            gap_percent = ((current_price - prev_close) / prev_close) * 100
                            
                            # Get volume from daily bar or minute bar
                            volume = 0
                            if daily_bar:
                                volume = daily_bar.get('v', 0)
                            elif minute_bar:
                                volume = minute_bar.get('v', 0)
                            
                            print(f"\n{symbol}:")
                            print(f"  Previous Close: ${prev_close:.2f}")
                            print(f"  Current Price:  ${current_price:.2f}")
                            print(f"  Gap: {gap_percent:+.2f}%")
                            print(f"  Volume: {volume:,.0f}")
                            print(f"  Trade Time: {latest_trade.get('t', 'N/A')}")
            else:
                error = await response.text()
                print(f"Error: {error}")

async def test_alpaca_screener():
    """Test screening for gappers using Alpaca"""
    headers = {
        'APCA-API-KEY-ID': ALPACA_API_KEY,
        'APCA-API-SECRET-KEY': ALPACA_SECRET_KEY
    }
    
    print("\n\nScreening for Pre-market Gappers")
    print("-" * 50)
    
    async with aiohttp.ClientSession() as session:
        # First, get list of active stocks
        # We'll use most active stocks endpoint as a starting point
        url = f"{ALPACA_BASE_URL}/stocks/snapshots"
        params = {
            'feed': 'iex'  # Use IEX feed
        }
        
        # For testing, let's check some known volatile stocks
        test_symbols = ['AAPL', 'NVDA', 'TSLA', 'AMD', 'META', 'PLTR', 'SOFI', 'RIVN', 'LCID', 'NIO',
                       'COIN', 'MARA', 'RIOT', 'SQ', 'ROKU', 'SNAP', 'PINS', 'UBER', 'LYFT', 'ABNB']
        
        params['symbols'] = ','.join(test_symbols)
        
        async with session.get(url, headers=headers, params=params) as response:
            if response.status == 200:
                data = await response.json()
                
                gappers = []
                for symbol, snapshot in data.items():
                    if symbol == 'meta':
                        continue
                    
                    latest_trade = snapshot.get('latestTrade', {})
                    prev_daily = snapshot.get('prevDailyBar', {})
                    
                    if latest_trade and prev_daily:
                        current_price = latest_trade.get('p', 0)
                        prev_close = prev_daily.get('c', 0)
                        
                        # Apply filters
                        if prev_close > 0 and 2 <= current_price <= 20:
                            gap_percent = ((current_price - prev_close) / prev_close) * 100
                            
                            if abs(gap_percent) >= 5:  # 5% gap either direction
                                gappers.append({
                                    'symbol': symbol,
                                    'gap': gap_percent,
                                    'price': current_price,
                                    'prev_close': prev_close
                                })
                
                # Sort by gap percentage
                gappers.sort(key=lambda x: abs(x['gap']), reverse=True)
                
                print(f"Found {len(gappers)} stocks with 5%+ gaps:\n")
                for g in gappers:
                    direction = "📈" if g['gap'] > 0 else "📉"
                    print(f"{direction} {g['symbol']:6s}: {g['gap']:+6.2f}% (${g['prev_close']:.2f} -> ${g['price']:.2f})")

if __name__ == "__main__":
    print("Testing Alpaca API for Pre-market Data")
    print("=" * 50)
    asyncio.run(test_alpaca_snapshots())
    asyncio.run(test_alpaca_screener())