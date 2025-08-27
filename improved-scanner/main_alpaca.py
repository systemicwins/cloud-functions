"""
Google Cloud Function - Improved Scanner with Alpaca for Pre-market Data
Uses Alpaca's snapshot API which includes pre-market prices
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
# from google.cloud import secretmanager  # Not needed for local testing

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Get configuration from environment
PROJECT_ID = os.environ.get('GCP_PROJECT', 'booming-market')
ALPACA_API_KEY = os.environ.get('ALPACA_API_KEY')
ALPACA_SECRET_KEY = os.environ.get('ALPACA_SECRET_KEY')
FMP_API_KEY = os.environ.get('FMP_API_KEY')
REDIS_HOST = os.environ.get('REDIS_HOST', '10.202.184.27')
REDIS_PORT = int(os.environ.get('REDIS_PORT', 6379))

# Initialize Redis connection
redis_client = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)

class AlpacaScanner:
    """Scanner using Alpaca for pre-market data"""
    
    # Scanning criteria
    MIN_GAP_PERCENT = 10.0
    MAX_PRICE = 20.0
    MIN_PRICE = 2.0
    MAX_TRADEABLE_FLOAT = 10_000_000  # 10M shares
    MIN_RELATIVE_VOLUME = 2.0  # Lower threshold for pre-market
    MIN_VOLUME = 10000  # Minimum pre-market volume
    
    def __init__(self):
        self.alpaca_api_key = ALPACA_API_KEY
        self.alpaca_secret_key = ALPACA_SECRET_KEY
        self.fmp_api_key = FMP_API_KEY
        self.alpaca_base_url = "https://data.alpaca.markets/v2"
        self.fmp_base_url = "https://financialmodelingprep.com/api/v3"
        self.est = pytz.timezone('US/Eastern')
    
    async def get_alpaca_snapshots(self) -> Dict:
        """Get all stock snapshots from Alpaca"""
        headers = {
            'APCA-API-KEY-ID': self.alpaca_api_key,
            'APCA-API-SECRET-KEY': self.alpaca_secret_key
        }
        
        url = f"{self.alpaca_base_url}/stocks/snapshots"
        params = {
            'feed': 'iex',  # IEX feed (works with provided credentials)
            'asof': datetime.now(self.est).isoformat()
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers=headers, params=params) as response:
                if response.status != 200:
                    logger.error(f"Alpaca API error: {response.status}")
                    error_text = await response.text()
                    logger.error(f"Error details: {error_text}")
                    return {}
                
                data = await response.json()
                return data
    
    async def get_stock_profile(self, ticker: str) -> Dict:
        """Get stock profile including shares outstanding from FMP"""
        url = f"{self.fmp_base_url}/profile/{ticker}"
        params = {"apikey": self.fmp_api_key}
        
        async with aiohttp.ClientSession() as session:
            try:
                async with session.get(url, params=params, timeout=10) as response:
                    if response.status == 200:
                        data = await response.json()
                        if data and len(data) > 0:
                            return data[0]
            except:
                pass
        return {}
    
    async def get_shares_float(self, ticker: str) -> float:
        """Get shares float from FMP"""
        url = f"{self.fmp_base_url}/shares_float"
        params = {"symbol": ticker, "apikey": self.fmp_api_key}
        
        async with aiohttp.ClientSession() as session:
            try:
                async with session.get(url, params=params, timeout=10) as response:
                    if response.status == 200:
                        data = await response.json()
                        if data and len(data) > 0:
                            return data[0].get('floatShares', 0)
            except:
                pass
        return 0
    
    async def get_institutional_holdings(self, ticker: str) -> float:
        """Get institutional holdings from FMP"""
        url = f"{self.fmp_base_url}/institutional-holder/{ticker}"
        params = {"apikey": self.fmp_api_key}
        
        async with aiohttp.ClientSession() as session:
            try:
                async with session.get(url, params=params, timeout=10) as response:
                    if response.status == 200:
                        data = await response.json()
                        if data:
                            # Get most recent quarter
                            latest_date = max(h.get('dateReported', '') for h in data)
                            latest = [h for h in data if h.get('dateReported') == latest_date]
                            return sum(h.get('shares', 0) for h in latest)
            except:
                pass
        return 0
    
    async def get_insider_holdings(self, ticker: str) -> float:
        """Get insider holdings from FMP"""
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
                            return sum(holdings.values())
            except:
                pass
        return 0
    
    async def check_news(self, ticker: str) -> Tuple[bool, int]:
        """Quick news check"""
        url = f"{self.fmp_base_url}/stock_news"
        params = {"tickers": ticker, "limit": 5, "apikey": self.fmp_api_key}
        
        try:
            async with aiohttp.ClientSession() as session:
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
        """Main scanning function using Alpaca data"""
        logger.info("Starting Alpaca-powered pre-market scan")
        
        # Get all snapshots from Alpaca
        snapshots = await self.get_alpaca_snapshots()
        if not snapshots:
            logger.error("Failed to get Alpaca snapshots")
            return []
        
        logger.info(f"Analyzing {len(snapshots)} stocks from Alpaca")
        
        # Process snapshots to find gappers
        potential_gappers = []
        
        for symbol, snapshot in snapshots.items():
            if symbol == 'meta':  # Skip metadata
                continue
            
            # Skip special tickers
            if '.' in symbol or '-' in symbol or len(symbol) > 5:
                continue
            
            latest_trade = snapshot.get('latestTrade', {})
            prev_daily = snapshot.get('prevDailyBar', {})
            minute_bar = snapshot.get('minuteBar', {})
            daily_bar = snapshot.get('dailyBar', {})
            
            if not latest_trade or not prev_daily:
                continue
            
            current_price = latest_trade.get('p', 0)
            prev_close = prev_daily.get('c', 0)
            
            # Get volume from minute bar or daily bar
            volume = 0
            if minute_bar:
                volume = minute_bar.get('v', 0)
            elif daily_bar:
                volume = daily_bar.get('v', 0)
            
            if prev_close == 0 or current_price == 0:
                continue
            
            gap_percent = ((current_price - prev_close) / prev_close) * 100
            
            # Apply filters
            if (gap_percent >= self.MIN_GAP_PERCENT and 
                self.MIN_PRICE <= current_price <= self.MAX_PRICE and
                volume >= self.MIN_VOLUME):
                
                # Get average volume from previous day
                avg_volume = prev_daily.get('v', 100000)
                relative_volume = volume / avg_volume if avg_volume > 0 else 0
                
                if relative_volume >= self.MIN_RELATIVE_VOLUME:
                    potential_gappers.append({
                        'ticker': symbol,
                        'price': current_price,
                        'prev_close': prev_close,
                        'gap_percent': gap_percent,
                        'volume': volume,
                        'avg_volume': avg_volume,
                        'relative_volume': relative_volume,
                        'trade_time': latest_trade.get('t', '')
                    })
        
        logger.info(f"Found {len(potential_gappers)} potential gappers")
        
        # Get additional data for qualified gappers
        qualified_gappers = []
        
        for gapper in potential_gappers[:30]:  # Limit to top 30 to avoid timeout
            ticker = gapper['ticker']
            
            # Get stock profile for shares outstanding
            profile = await self.get_stock_profile(ticker)
            outstanding = profile.get('mktCap', 0) / gapper['price'] if gapper['price'] > 0 else 0
            
            if outstanding == 0:
                # Try to get float shares as fallback
                outstanding = await self.get_shares_float(ticker)
            
            if outstanding == 0:
                # Skip if we can't get shares data
                continue
            
            # Get ownership data
            inst_shares, insider_shares = await asyncio.gather(
                self.get_institutional_holdings(ticker),
                self.get_insider_holdings(ticker)
            )
            
            # Calculate tradeable float
            tradeable_float = outstanding - inst_shares - insider_shares
            tradeable_float = max(0, tradeable_float)
            
            # Apply tradeable float filter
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
                'source': 'alpaca',
                'last_trade_time': gapper['trade_time']
            })
            
            # Rate limiting
            await asyncio.sleep(0.1)
        
        # Sort by gap percentage
        qualified_gappers.sort(key=lambda x: x['change_percent'], reverse=True)
        
        logger.info(f"Found {len(qualified_gappers)} qualified gappers with tradeable float < 10M")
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
    scanner = AlpacaScanner()
    results = await scanner.scan()
    
    if results:
        # Store in Redis
        redis_client.setex('gappers:current', 300, json.dumps(results))  # 5 minute TTL
        redis_client.set('gappers:last_scan', datetime.now().isoformat())
        redis_client.set('gappers:source', 'alpaca')
        
        # Also store top 10
        top_10 = results[:10]
        redis_client.setex('gappers:top10', 300, json.dumps(top_10))
        
        logger.info(f"Stored {len(results)} gappers in Redis (Alpaca data)")
    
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
            'source': 'alpaca',
            'timestamp': datetime.now().isoformat()
        }, 200
    except Exception as e:
        logger.error(f"Scanner error: {e}")
        return {'status': 'error', 'error': str(e)}, 500

def scanner_pubsub(event, context):
    """
    Pub/Sub triggered Cloud Function
    Alternative to HTTP trigger
    """
    if not is_market_hours():
        logger.info("Outside market hours, skipping scan")
        return
    
    try:
        results = asyncio.run(run_scanner())
        logger.info(f"Scan complete: {len(results)} gappers found (Alpaca)")
    except Exception as e:
        logger.error(f"Scanner error: {e}")
        raise

# For local testing
if __name__ == "__main__":
    # Set test credentials
    os.environ['ALPACA_API_KEY'] = 'PKJ4TQUIY00QXEL2I7UL'
    os.environ['ALPACA_SECRET_KEY'] = 'yYRAeXgLSbaenXsfay6jgpwB9Mh52rhhrSoyiswv'
    os.environ['FMP_API_KEY'] = 'BiNbCLiPPz7LmMkDuMAfB6Bdj0AJTMxO'
    
    asyncio.run(run_scanner())