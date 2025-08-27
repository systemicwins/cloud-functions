"""
Google Cloud Function - Smart Polygon Scanner for Pre-market
Efficiently finds gappers using Polygon's snapshot and aggregates
"""

import os
import json
import asyncio
import aiohttp
import logging
from datetime import datetime, timedelta
import pytz
from typing import Dict, List, Optional, Tuple
import redis

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Get configuration from environment
PROJECT_ID = os.environ.get('GCP_PROJECT', 'booming-market')
POLYGON_API_KEY = os.environ.get('POLYGON_API_KEY', 'L9LXhpfjjRZKpWA_y6CIy_f0cpjvfuT3')
FMP_API_KEY = os.environ.get('FMP_API_KEY')
REDIS_HOST = os.environ.get('REDIS_HOST', '10.202.184.27')
REDIS_PORT = int(os.environ.get('REDIS_PORT', 6379))

# Initialize Redis connection
redis_client = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)

class SmartPolygonScanner:
    """Smart scanner using Polygon efficiently"""
    
    # Scanning criteria
    MIN_GAP_PERCENT = 10.0
    MAX_PRICE = 20.0
    MIN_PRICE = 2.0
    MAX_TRADEABLE_FLOAT = 10_000_000  # 10M shares
    MIN_RELATIVE_VOLUME = 2.0
    MIN_VOLUME = 10000
    MAX_SYMBOLS_TO_CHECK = 200  # Limit API calls
    
    def __init__(self):
        self.polygon_api_key = POLYGON_API_KEY
        self.fmp_api_key = FMP_API_KEY
        self.fmp_base_url = "https://financialmodelingprep.com/api/v3"
        self.est = pytz.timezone('US/Eastern')
    
    async def get_top_movers(self) -> List[str]:
        """Get top movers from yesterday to focus our search"""
        symbols = []
        
        async with aiohttp.ClientSession() as session:
            # Get gainers
            url = "https://api.polygon.io/v2/snapshot/locale/us/markets/stocks/gainers"
            params = {"apiKey": self.polygon_api_key}
            
            async with session.get(url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    tickers = data.get('tickers', [])
                    for t in tickers[:50]:  # Top 50 gainers
                        symbol = t.get('ticker')
                        if symbol and '.' not in symbol and '-' not in symbol:
                            symbols.append(symbol)
            
            # Get most active
            url = "https://api.polygon.io/v2/snapshot/locale/us/markets/stocks/tickers"
            
            # Get specific high-volume symbols that often gap
            common_gappers = ['AAPL', 'NVDA', 'TSLA', 'AMD', 'META', 'PLTR', 'SOFI', 
                             'RIVN', 'LCID', 'NIO', 'COIN', 'MARA', 'RIOT', 'SQ', 
                             'ROKU', 'SNAP', 'PINS', 'UBER', 'LYFT', 'ABNB', 'HOOD',
                             'DKNG', 'RBLX', 'U', 'NET', 'CRWD', 'PANW', 'ZS', 'OKTA']
            
            params = {"tickers": ','.join(common_gappers), "apiKey": self.polygon_api_key}
            
            async with session.get(url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    tickers = data.get('tickers', [])
                    for t in tickers:
                        symbol = t.get('ticker')
                        if symbol and symbol not in symbols:
                            symbols.append(symbol)
        
        return symbols[:self.MAX_SYMBOLS_TO_CHECK]
    
    async def get_premarket_data(self, symbol: str) -> Dict:
        """Get pre-market data for a symbol"""
        today = datetime.now(self.est).strftime('%Y-%m-%d')
        
        async with aiohttp.ClientSession() as session:
            # Get snapshot for previous close
            snap_url = f"https://api.polygon.io/v2/snapshot/locale/us/markets/stocks/tickers/{symbol}"
            snap_params = {"apiKey": self.polygon_api_key}
            
            # Get minute bars for current price
            bars_url = f"https://api.polygon.io/v2/aggs/ticker/{symbol}/range/5/minute/{today}/{today}"
            bars_params = {"apiKey": self.polygon_api_key}
            
            # Make both requests concurrently
            async with session.get(snap_url, params=snap_params) as snap_resp, \
                       session.get(bars_url, params=bars_params) as bars_resp:
                
                if snap_resp.status == 200 and bars_resp.status == 200:
                    snap_data = await snap_resp.json()
                    bars_data = await bars_resp.json()
                    
                    ticker = snap_data.get('ticker', {})
                    prev_day = ticker.get('prevDay', {})
                    prev_close = prev_day.get('c', 0)
                    prev_volume = prev_day.get('v', 0)
                    outstanding = ticker.get('outstanding_shares', 0)
                    
                    results = bars_data.get('results', [])
                    
                    if prev_close > 0 and results:
                        latest = results[-1]
                        current_price = latest.get('c', 0)
                        volume = sum(r.get('v', 0) for r in results)
                        
                        if current_price > 0:
                            gap_percent = ((current_price - prev_close) / prev_close) * 100
                            rel_volume = volume / prev_volume if prev_volume > 0 else 0
                            
                            return {
                                'symbol': symbol,
                                'price': current_price,
                                'prev_close': prev_close,
                                'gap_percent': gap_percent,
                                'volume': volume,
                                'avg_volume': prev_volume,
                                'relative_volume': rel_volume,
                                'outstanding_shares': outstanding
                            }
        
        return None
    
    async def get_institutional_holdings(self, ticker: str) -> float:
        """Get institutional holdings from FMP (cached)"""
        cache_key = f"inst:{ticker}"
        cached = redis_client.get(cache_key)
        if cached:
            return float(cached)
        
        url = f"{self.fmp_base_url}/institutional-holder/{ticker}"
        params = {"apikey": self.fmp_api_key}
        
        async with aiohttp.ClientSession() as session:
            try:
                async with session.get(url, params=params, timeout=10) as response:
                    if response.status == 200:
                        data = await response.json()
                        if data:
                            latest_date = max(h.get('dateReported', '') for h in data)
                            latest = [h for h in data if h.get('dateReported') == latest_date]
                            shares = sum(h.get('shares', 0) for h in latest)
                            redis_client.setex(cache_key, 86400, str(shares))
                            return shares
            except:
                pass
        return 0
    
    async def get_insider_holdings(self, ticker: str) -> float:
        """Get insider holdings from FMP (cached)"""
        cache_key = f"insider:{ticker}"
        cached = redis_client.get(cache_key)
        if cached:
            return float(cached)
        
        url = f"{self.fmp_base_url}/insider-trading"
        params = {"symbol": ticker, "apikey": self.fmp_api_key, "limit": 50}
        
        async with aiohttp.ClientSession() as session:
            try:
                async with session.get(url, params=params, timeout=10) as response:
                    if response.status == 200:
                        data = await response.json()
                        if data:
                            holdings = {}
                            for t in data:
                                reporter = t.get('reportingName', '')
                                shares = t.get('postTransactionShares', 0)
                                if reporter and shares > 0:
                                    holdings[reporter] = max(holdings.get(reporter, 0), shares)
                            total = sum(holdings.values())
                            redis_client.setex(cache_key, 86400, str(total))
                            return total
            except:
                pass
        return 0
    
    async def check_news(self, ticker: str) -> Tuple[bool, int]:
        """Quick news check"""
        url = f"{self.fmp_base_url}/stock_news"
        params = {"tickers": ticker, "limit": 5, "apikey": self.fmp_api_key}
        
        async with aiohttp.ClientSession() as session:
            try:
                async with session.get(url, params=params, timeout=10) as response:
                    if response.status == 200:
                        data = await response.json()
                        if data:
                            cutoff = datetime.now() - timedelta(hours=24)
                            recent = [n for n in data if 
                                     datetime.fromisoformat(n.get('publishedDate', '').replace('Z', '+00:00')) > cutoff]
                            return (len(recent) > 0, len(recent))
            except:
                pass
        return (False, 0)
    
    async def scan(self) -> List[Dict]:
        """Main scanning function using smart strategy"""
        logger.info("Starting smart Polygon pre-market scan")
        
        # Step 1: Get focused list of symbols to check
        symbols_to_check = await self.get_top_movers()
        logger.info(f"Checking {len(symbols_to_check)} potential movers")
        
        # Step 2: Get pre-market data for these symbols
        potential_gappers = []
        
        # Process in batches
        batch_size = 10
        for i in range(0, len(symbols_to_check), batch_size):
            batch = symbols_to_check[i:i+batch_size]
            
            tasks = [self.get_premarket_data(symbol) for symbol in batch]
            results = await asyncio.gather(*tasks)
            
            for data in results:
                if data and data['gap_percent'] >= self.MIN_GAP_PERCENT:
                    if (self.MIN_PRICE <= data['price'] <= self.MAX_PRICE and
                        data['volume'] >= self.MIN_VOLUME and
                        data['relative_volume'] >= self.MIN_RELATIVE_VOLUME):
                        potential_gappers.append(data)
        
        logger.info(f"Found {len(potential_gappers)} potential gappers")
        
        # Step 3: Get additional data for qualified gappers
        qualified_gappers = []
        
        for gapper in potential_gappers:
            ticker = gapper['symbol']
            
            # Get ownership data
            inst_shares, insider_shares = await asyncio.gather(
                self.get_institutional_holdings(ticker),
                self.get_insider_holdings(ticker)
            )
            
            # Calculate tradeable float
            outstanding = gapper['outstanding_shares']
            if outstanding == 0:
                outstanding = 1000000000  # Default to 1B if unknown
            
            tradeable_float = outstanding - inst_shares - insider_shares
            tradeable_float = max(0, tradeable_float)
            
            # Apply filter
            if tradeable_float > self.MAX_TRADEABLE_FLOAT:
                continue
            
            # Check news
            has_news, news_count = await self.check_news(ticker)
            
            # Add to qualified list
            qualified_gappers.append({
                'symbol': ticker,
                'price': gapper['price'],
                'previous_close': gapper['prev_close'],
                'change_percent': gapper['gap_percent'],
                'volume': gapper['volume'],
                'avg_volume': gapper['avg_volume'],
                'relative_volume': gapper['relative_volume'],
                'outstanding_shares': outstanding,
                'tradeable_float': tradeable_float,
                'insider_shares': insider_shares,
                'institutional_shares': inst_shares,
                'locked_percent': ((inst_shares + insider_shares) / outstanding * 100) if outstanding > 0 else 0,
                'has_news': has_news,
                'news_count': news_count,
                'timestamp': datetime.now(self.est).isoformat(),
                'source': 'polygon_smart'
            })
        
        # Sort by gap percentage
        qualified_gappers.sort(key=lambda x: x['change_percent'], reverse=True)
        
        logger.info(f"Found {len(qualified_gappers)} qualified gappers")
        return qualified_gappers

def is_market_hours():
    """Check if market is open for scanning"""
    est = pytz.timezone('US/Eastern')
    now = datetime.now(est)
    
    # Check weekday (Mon=0, Sun=6)
    if now.weekday() >= 5:  # Weekend
        return False
    
    # Check time (7 AM - 9:30 AM pre-market)
    current_time = now.time()
    market_start = datetime.strptime("07:00", "%H:%M").time()
    market_end = datetime.strptime("09:30", "%H:%M").time()
    
    return market_start <= current_time <= market_end

async def run_scanner():
    """Run the scanner and store results in Redis"""
    scanner = SmartPolygonScanner()
    results = await scanner.scan()
    
    if results:
        # Store in Redis
        redis_client.setex('gappers:current', 300, json.dumps(results))  # 5 minute TTL
        redis_client.set('gappers:last_scan', datetime.now().isoformat())
        redis_client.set('gappers:source', 'polygon_smart')
        
        # Also store top 10
        top_10 = results[:10]
        redis_client.setex('gappers:top10', 300, json.dumps(top_10))
        
        logger.info(f"Stored {len(results)} gappers in Redis")
    
    return results

def scanner_function(request):
    """
    HTTP Cloud Function entry point
    Triggered by Cloud Scheduler every 5 minutes during market hours
    """
    # Check if market is open
    if not is_market_hours():
        return {'status': 'skipped', 'reason': 'Outside market hours'}, 200
    
    # Run the scanner
    try:
        results = asyncio.run(run_scanner())
        return {
            'status': 'success',
            'count': len(results),
            'source': 'polygon_smart',
            'timestamp': datetime.now().isoformat()
        }, 200
    except Exception as e:
        logger.error(f"Scanner error: {e}")
        return {'status': 'error', 'error': str(e)}, 500

# For local testing
if __name__ == "__main__":
    asyncio.run(run_scanner())