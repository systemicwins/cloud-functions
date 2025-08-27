"""
Google Cloud Function - Optimized Polygon Scanner for Pre-market
Uses Polygon's efficient snapshot API and aggregates for real pre-market data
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

class OptimizedPolygonScanner:
    """Optimized scanner using Polygon for pre-market data"""
    
    # Scanning criteria
    MIN_GAP_PERCENT = 10.0
    MAX_PRICE = 20.0
    MIN_PRICE = 2.0
    MAX_TRADEABLE_FLOAT = 10_000_000  # 10M shares
    MIN_RELATIVE_VOLUME = 2.0  # Lower threshold for pre-market
    MIN_VOLUME = 10000  # Minimum pre-market volume
    
    def __init__(self):
        self.polygon_api_key = POLYGON_API_KEY
        self.fmp_api_key = FMP_API_KEY
        self.fmp_base_url = "https://financialmodelingprep.com/api/v3"
        self.est = pytz.timezone('US/Eastern')
        self.session = None
    
    async def __aenter__(self):
        self.session = aiohttp.ClientSession()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.session:
            await self.session.close()
    
    async def get_all_snapshots(self) -> Dict:
        """Get snapshots for ALL tickers from Polygon"""
        url = "https://api.polygon.io/v2/snapshot/locale/us/markets/stocks/tickers"
        params = {"apiKey": self.polygon_api_key}
        
        async with self.session.get(url, params=params) as response:
            if response.status != 200:
                logger.error(f"Polygon API error: {response.status}")
                return {}
            
            data = await response.json()
            return data.get('tickers', [])
    
    async def get_premarket_prices(self, symbol: str) -> Tuple[float, float, float]:
        """Get current pre-market price, volume, and trade time for a symbol"""
        today = datetime.now(self.est).strftime('%Y-%m-%d')
        
        # Get minute bars for today (includes pre-market)
        url = f"https://api.polygon.io/v2/aggs/ticker/{symbol}/range/1/minute/{today}/{today}"
        params = {"apiKey": self.polygon_api_key}
        
        async with self.session.get(url, params=params) as response:
            if response.status == 200:
                data = await response.json()
                results = data.get('results', [])
                
                if results:
                    # Get latest bar and calculate total volume
                    latest = results[-1]
                    total_volume = sum(r.get('v', 0) for r in results)
                    
                    return (
                        latest.get('c', 0),  # Latest price
                        total_volume,         # Total pre-market volume
                        latest.get('t', 0)    # Timestamp
                    )
        
        return 0, 0, 0
    
    async def get_stock_profile(self, ticker: str) -> Dict:
        """Get stock profile including shares outstanding from FMP"""
        # Check Redis cache first
        cache_key = f"profile:{ticker}"
        cached = redis_client.get(cache_key)
        if cached:
            return json.loads(cached)
        
        url = f"{self.fmp_base_url}/profile/{ticker}"
        params = {"apikey": self.fmp_api_key}
        
        try:
            async with self.session.get(url, params=params, timeout=10) as response:
                if response.status == 200:
                    data = await response.json()
                    if data and len(data) > 0:
                        profile = data[0]
                        # Cache for 24 hours
                        redis_client.setex(cache_key, 86400, json.dumps(profile))
                        return profile
        except:
            pass
        return {}
    
    async def get_institutional_holdings(self, ticker: str) -> float:
        """Get institutional holdings from FMP (cached)"""
        cache_key = f"inst:{ticker}"
        cached = redis_client.get(cache_key)
        if cached:
            return float(cached)
        
        url = f"{self.fmp_base_url}/institutional-holder/{ticker}"
        params = {"apikey": self.fmp_api_key}
        
        try:
            async with self.session.get(url, params=params, timeout=10) as response:
                if response.status == 200:
                    data = await response.json()
                    if data:
                        # Get most recent quarter
                        latest_date = max(h.get('dateReported', '') for h in data)
                        latest = [h for h in data if h.get('dateReported') == latest_date]
                        shares = sum(h.get('shares', 0) for h in latest)
                        # Cache for 24 hours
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
        
        try:
            async with self.session.get(url, params=params, timeout=10) as response:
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
                        # Cache for 24 hours
                        redis_client.setex(cache_key, 86400, str(total))
                        return total
        except:
            pass
        return 0
    
    async def check_news(self, ticker: str) -> Tuple[bool, int]:
        """Quick news check (cached)"""
        cache_key = f"news:{ticker}"
        cached = redis_client.get(cache_key)
        if cached:
            data = json.loads(cached)
            return data['has_news'], data['count']
        
        url = f"{self.fmp_base_url}/stock_news"
        params = {"tickers": ticker, "limit": 5, "apikey": self.fmp_api_key}
        
        try:
            async with self.session.get(url, params=params, timeout=10) as response:
                if response.status == 200:
                    data = await response.json()
                    if data:
                        cutoff = datetime.now() - timedelta(hours=24)
                        recent = [n for n in data if 
                                 datetime.fromisoformat(n.get('publishedDate', '').replace('Z', '+00:00')) > cutoff]
                        result = {'has_news': len(recent) > 0, 'count': len(recent)}
                        # Cache for 1 hour
                        redis_client.setex(cache_key, 3600, json.dumps(result))
                        return result['has_news'], result['count']
        except:
            pass
        return False, 0
    
    async def scan(self) -> List[Dict]:
        """Main scanning function using optimized Polygon strategy"""
        logger.info("Starting optimized Polygon pre-market scan")
        
        # Step 1: Get ALL tickers snapshot (very fast - ~0.2s)
        all_tickers = await self.get_all_snapshots()
        if not all_tickers:
            logger.error("Failed to get Polygon snapshots")
            return []
        
        logger.info(f"Got {len(all_tickers)} total tickers from Polygon")
        
        # Step 2: Filter for actively trading stocks with basic criteria
        active_tickers = []
        ticker_map = {}  # Store ticker data for later use
        
        for ticker_data in all_tickers:
            symbol = ticker_data['ticker']
            
            # Skip special tickers
            if '.' in symbol or '-' in symbol or len(symbol) > 5:
                continue
            
            # Check if actively trading (has updates)
            if not ticker_data.get('updated'):
                continue
            
            prev_day = ticker_data.get('prevDay', {})
            prev_close = prev_day.get('c', 0)
            prev_volume = prev_day.get('v', 0)
            
            # Basic price filter on previous close
            if prev_close < self.MIN_PRICE or prev_close > self.MAX_PRICE:
                continue
            
            # Store for processing
            active_tickers.append(symbol)
            ticker_map[symbol] = {
                'prev_close': prev_close,
                'prev_volume': prev_volume,
                'outstanding_shares': ticker_data.get('outstanding_shares', 0)
            }
        
        logger.info(f"Found {len(active_tickers)} actively trading stocks in range")
        
        # Cache the active universe in Redis
        redis_client.setex('market:active_tickers', 300, json.dumps(active_tickers))
        redis_client.setex('market:ticker_map', 300, json.dumps(ticker_map))
        
        # Step 3: Get current prices for active tickers (batch process)
        potential_gappers = []
        
        # Process in batches to avoid overwhelming
        batch_size = 50
        for i in range(0, len(active_tickers), batch_size):
            batch = active_tickers[i:i+batch_size]
            
            # Get prices concurrently for this batch
            tasks = [self.get_premarket_prices(symbol) for symbol in batch]
            results = await asyncio.gather(*tasks)
            
            for symbol, (current_price, volume, timestamp) in zip(batch, results):
                if current_price == 0 or volume < self.MIN_VOLUME:
                    continue
                
                ticker_info = ticker_map[symbol]
                prev_close = ticker_info['prev_close']
                prev_volume = ticker_info['prev_volume']
                
                # Calculate gap
                gap_percent = ((current_price - prev_close) / prev_close) * 100
                
                # Check gap threshold
                if gap_percent < self.MIN_GAP_PERCENT:
                    continue
                
                # Calculate relative volume
                relative_volume = volume / prev_volume if prev_volume > 0 else 0
                if relative_volume < self.MIN_RELATIVE_VOLUME:
                    continue
                
                potential_gappers.append({
                    'ticker': symbol,
                    'price': current_price,
                    'prev_close': prev_close,
                    'gap_percent': gap_percent,
                    'volume': volume,
                    'avg_volume': prev_volume,
                    'relative_volume': relative_volume,
                    'outstanding_shares': ticker_info['outstanding_shares'],
                    'timestamp': timestamp
                })
        
        logger.info(f"Found {len(potential_gappers)} potential gappers")
        
        # Step 4: Get additional data for top gappers
        # Sort by gap percentage and take top candidates
        potential_gappers.sort(key=lambda x: x['gap_percent'], reverse=True)
        qualified_gappers = []
        
        for gapper in potential_gappers[:30]:  # Limit to top 30
            ticker = gapper['ticker']
            
            # Get ownership data (cached)
            inst_shares, insider_shares, (has_news, news_count) = await asyncio.gather(
                self.get_institutional_holdings(ticker),
                self.get_insider_holdings(ticker),
                self.check_news(ticker)
            )
            
            # Get shares outstanding
            outstanding = gapper['outstanding_shares']
            if outstanding == 0:
                # Try to get from profile
                profile = await self.get_stock_profile(ticker)
                if profile:
                    market_cap = profile.get('mktCap', 0)
                    if market_cap > 0 and gapper['price'] > 0:
                        outstanding = market_cap / gapper['price']
            
            if outstanding == 0:
                continue
            
            # Calculate tradeable float
            tradeable_float = outstanding - inst_shares - insider_shares
            tradeable_float = max(0, tradeable_float)
            
            # Apply tradeable float filter
            if tradeable_float > self.MAX_TRADEABLE_FLOAT:
                continue
            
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
                'source': 'polygon_optimized'
            })
        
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
    async with OptimizedPolygonScanner() as scanner:
        results = await scanner.scan()
        
        if results:
            # Store in Redis
            redis_client.setex('gappers:current', 300, json.dumps(results))  # 5 minute TTL
            redis_client.set('gappers:last_scan', datetime.now().isoformat())
            redis_client.set('gappers:source', 'polygon_optimized')
            
            # Also store top 10
            top_10 = results[:10]
            redis_client.setex('gappers:top10', 300, json.dumps(top_10))
            
            logger.info(f"Stored {len(results)} gappers in Redis (Optimized Polygon)")
        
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
            'source': 'polygon_optimized',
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
        logger.info(f"Scan complete: {len(results)} gappers found (Optimized)")
    except Exception as e:
        logger.error(f"Scanner error: {e}")
        raise

# For local testing
if __name__ == "__main__":
    # Set test credentials
    os.environ['POLYGON_API_KEY'] = 'L9LXhpfjjRZKpWA_y6CIy_f0cpjvfuT3'
    os.environ['FMP_API_KEY'] = 'BiNbCLiPPz7LmMkDuMAfB6Bdj0AJTMxO'
    
    asyncio.run(run_scanner())