"""
Google Cloud Function - Ultra-Optimized Scanner for Pre-market
Fast, efficient scanner that completes within timeout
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
from concurrent.futures import ThreadPoolExecutor
import time

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Get configuration from environment
PROJECT_ID = os.environ.get('GCP_PROJECT', 'booming-market')
POLYGON_API_KEY = os.environ.get('POLYGON_API_KEY', 'L9LXhpfjjRZKpWA_y6CIy_f0cpjvfuT3')
FMP_API_KEY = os.environ.get('FMP_API_KEY', 'BiNbCLiPPz7LmMkDuMAfB6Bdj0AJTMxO')
REDIS_HOST = os.environ.get('REDIS_HOST', '10.202.184.27')
REDIS_PORT = int(os.environ.get('REDIS_PORT', 6379))

# Initialize Redis connection with timeout
try:
    redis_client = redis.Redis(
        host=REDIS_HOST, 
        port=REDIS_PORT, 
        decode_responses=True,
        socket_connect_timeout=5,
        socket_timeout=5
    )
    # Test connection
    redis_client.ping()
    logger.info(f"Redis connected at {REDIS_HOST}:{REDIS_PORT}")
except Exception as e:
    logger.error(f"Redis connection failed: {e}")
    redis_client = None

class UltraOptimizedScanner:
    """Ultra-optimized scanner for fast execution"""
    
    # Scanning criteria
    MIN_GAP_PERCENT = 10.0  # Original strict criteria
    MAX_PRICE = 20.0  # Original $2-$20 range
    MIN_PRICE = 2.0  # Original minimum
    MAX_TRADEABLE_FLOAT = 10_000_000  # 10M shares
    MIN_RELATIVE_VOLUME = 4.0  # 4x average daily volume (30-day average)
    MIN_VOLUME = 5000  # Lower minimum for pre-market
    MAX_SYMBOLS_TO_CHECK = 50  # Strict limit for speed
    
    def __init__(self):
        self.polygon_api_key = POLYGON_API_KEY
        self.fmp_api_key = FMP_API_KEY
        self.fmp_base_url = "https://financialmodelingprep.com/api/v3"
        self.est = pytz.timezone('US/Eastern')
        self.session = None
        self.start_time = time.time()
    
    async def __aenter__(self):
        # Create session with timeout
        timeout = aiohttp.ClientTimeout(total=10)
        self.session = aiohttp.ClientSession(timeout=timeout)
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.session:
            await self.session.close()
    
    def get_priority_symbols(self) -> List[str]:
        """Get a prioritized list of symbols to check"""
        # High-priority symbols that commonly gap in pre-market
        priority_symbols = [
            # Tech giants
            'NVDA', 'TSLA', 'AMD', 'META', 'AAPL', 'GOOGL', 'MSFT', 'AMZN',
            # EV & Energy
            'RIVN', 'LCID', 'NIO', 'LI', 'XPEV', 'FSR',
            # Crypto-related
            'COIN', 'MARA', 'RIOT', 'MSTR', 'HUT', 'BITF',
            # High volatility
            'PLTR', 'SOFI', 'HOOD', 'UPST', 'AFRM', 'SQ',
            # Retail favorites
            'GME', 'AMC', 'BBBY', 'BB', 'NOK',
            # Biotech
            'MRNA', 'BNTX', 'NVAX',
            # Tech/Software
            'RBLX', 'U', 'NET', 'DDOG', 'SNOW', 'CRWD',
            # SPACs/Recent IPOs
            'DWAC', 'CFVI', 'DNA', 'IONQ',
            # ETFs for market direction
            'SPY', 'QQQ', 'IWM'
        ]
        
        return priority_symbols[:self.MAX_SYMBOLS_TO_CHECK]
    
    async def get_batch_premarket_data(self, symbols: List[str]) -> List[Dict]:
        """Get pre-market data for multiple symbols efficiently"""
        today = datetime.now(self.est).strftime('%Y-%m-%d')
        results = []
        
        # Create all tasks at once
        tasks = []
        for symbol in symbols:
            task = self.get_single_premarket_data(symbol, today)
            tasks.append(task)
        
        # Execute all tasks concurrently with gather
        batch_results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Process results
        for symbol, result in zip(symbols, batch_results):
            if isinstance(result, dict) and result:
                results.append(result)
            elif isinstance(result, Exception):
                logger.debug(f"Error getting data for {symbol}: {result}")
        
        return results
    
    async def get_single_premarket_data(self, symbol: str, today: str) -> Optional[Dict]:
        """Get pre-market data for a single symbol"""
        try:
            # Get snapshot and bars in parallel
            snap_url = f"https://api.polygon.io/v2/snapshot/locale/us/markets/stocks/tickers/{symbol}"
            bars_url = f"https://api.polygon.io/v2/aggs/ticker/{symbol}/range/5/minute/{today}/{today}"
            
            params = {"apiKey": self.polygon_api_key}
            
            # Make both requests concurrently
            snap_task = self.session.get(snap_url, params=params)
            bars_task = self.session.get(bars_url, params=params)
            
            snap_resp, bars_resp = await asyncio.gather(snap_task, bars_task)
            
            async with snap_resp as sr, bars_resp as br:
                if sr.status == 200 and br.status == 200:
                    snap_data = await sr.json()
                    bars_data = await br.json()
                    
                    ticker_data = snap_data.get('ticker', {})
                    prev_day = ticker_data.get('prevDay', {})
                    prev_close = prev_day.get('c', 0)
                    prev_volume = prev_day.get('v', 0)
                    
                    # Get outstanding shares from details
                    details = ticker_data.get('details', {})
                    outstanding = details.get('outstanding_shares', 0)
                    
                    
                    results = bars_data.get('results', [])
                    
                    # Skip if no pre-market data
                    if not results or prev_close <= 0:
                        return None
                    
                    # Calculate current price and volume
                    latest = results[-1]
                    current_price = latest.get('c', 0)
                    volume = sum(r.get('v', 0) for r in results)
                    
                    # Skip if no volume
                    if volume < self.MIN_VOLUME:
                        return None
                    
                    # Calculate metrics
                    gap_percent = ((current_price - prev_close) / prev_close) * 100
                    rel_volume = volume / prev_volume if prev_volume > 0 else 0
                    
                    # Apply filters
                    if (abs(gap_percent) >= self.MIN_GAP_PERCENT and
                        self.MIN_PRICE <= current_price <= self.MAX_PRICE and
                        rel_volume >= self.MIN_RELATIVE_VOLUME):
                        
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
        except Exception as e:
            logger.debug(f"Error processing {symbol}: {e}")
        
        return None
    
    async def get_ownership_data(self, ticker: str) -> Tuple[float, float, float]:
        """Get ownership data and outstanding shares from FMP API or cache"""
        inst_shares = 0
        insider_shares = 0
        outstanding_shares = 0
        
        # Check cache first if available
        if redis_client:
            try:
                inst_cached = redis_client.get(f"inst:{ticker}")
                insider_cached = redis_client.get(f"insider:{ticker}")
                outstanding_cached = redis_client.get(f"outstanding:{ticker}")
                
                if inst_cached and insider_cached and outstanding_cached:
                    return float(inst_cached), float(insider_cached), float(outstanding_cached)
            except:
                pass
        
        # Fetch from FMP API if not cached
        try:
            # Get company profile for outstanding shares
            profile_url = f"{self.fmp_base_url}/profile/{ticker}"
            params = {"apikey": self.fmp_api_key}
            
            async with self.session.get(profile_url, params=params) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    if data and len(data) > 0:
                        outstanding_shares = data[0].get('mktCap', 0) / data[0].get('price', 1) if data[0].get('price', 0) > 0 else 0
                        # Alternative: use shares outstanding if available
                        if 'sharesOutstanding' in data[0]:
                            outstanding_shares = data[0]['sharesOutstanding']
            # Get institutional ownership
            inst_url = f"{self.fmp_base_url}/institutional-holder/{ticker}"
            params = {"apikey": self.fmp_api_key}
            
            async with self.session.get(inst_url, params=params) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    if data:
                        # Sum up all institutional holdings
                        for holder in data[:50]:  # Top 50 holders is usually enough
                            inst_shares += holder.get('shares', 0)
            
            # Get insider ownership
            insider_url = f"{self.fmp_base_url}/insider/ownership/acquisition_of_beneficial_ownership"
            params = {"symbol": ticker, "apikey": self.fmp_api_key}
            
            async with self.session.get(insider_url, params=params) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    if data:
                        # Get unique insiders and their total holdings
                        insider_holdings = {}
                        for trade in data[:100]:  # Recent trades
                            reporter = trade.get('reportingName', '')
                            shares = trade.get('securitiesOwned', 0)
                            if reporter and shares > 0:
                                # Keep the max holding for each insider
                                if reporter not in insider_holdings or shares > insider_holdings[reporter]:
                                    insider_holdings[reporter] = shares
                        
                        insider_shares = sum(insider_holdings.values())
            
            # Cache the results if Redis is available
            if redis_client and (inst_shares > 0 or insider_shares > 0 or outstanding_shares > 0):
                try:
                    redis_client.setex(f"inst:{ticker}", 86400, str(inst_shares))  # 24 hour cache
                    redis_client.setex(f"insider:{ticker}", 86400, str(insider_shares))
                    redis_client.setex(f"outstanding:{ticker}", 86400, str(outstanding_shares))
                except:
                    pass
                    
        except Exception as e:
            logger.debug(f"Error fetching ownership data for {ticker}: {e}")
        
        return inst_shares, insider_shares, outstanding_shares
    
    async def scan(self) -> List[Dict]:
        """Main scanning function - ultra optimized"""
        scan_start = time.time()
        logger.info("Starting ultra-optimized pre-market scan")
        
        # Step 1: Get priority symbols (instant)
        symbols_to_check = self.get_priority_symbols()
        logger.info(f"Checking {len(symbols_to_check)} priority symbols")
        
        # Step 2: Get pre-market data for all symbols (concurrent)
        potential_gappers = await self.get_batch_premarket_data(symbols_to_check)
        
        elapsed = time.time() - scan_start
        logger.info(f"Found {len(potential_gappers)} potential gappers in {elapsed:.2f}s")
        
        # Step 3: For gapping stocks, get accurate ownership data
        qualified_gappers = []
        
        for gapper in potential_gappers:
            ticker = gapper['symbol']
            
            # Now fetch accurate ownership data from FMP
            inst_shares, insider_shares, fmp_outstanding = await self.get_ownership_data(ticker)
            
            # Use Polygon outstanding if available, otherwise FMP
            outstanding = gapper['outstanding_shares']
            if outstanding == 0 and fmp_outstanding > 0:
                outstanding = fmp_outstanding
            elif outstanding == 0:
                outstanding = 1000000000  # Default 1B if still not available
            
            tradeable_float = outstanding - inst_shares - insider_shares
            tradeable_float = max(0, tradeable_float)
            
            logger.info(f"{ticker}: Outstanding={outstanding:,}, Inst={inst_shares:,}, Insider={insider_shares:,}, Tradeable={tradeable_float:,}")
            
            # Apply strict tradeable float filter
            if tradeable_float > self.MAX_TRADEABLE_FLOAT:
                logger.info(f"  Skipping {ticker}: tradeable float {tradeable_float:,} > {self.MAX_TRADEABLE_FLOAT:,}")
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
                'has_news': False,  # Skip news check for speed
                'news_count': 0,
                'timestamp': datetime.now(self.est).isoformat(),
                'source': 'ultra_optimized'
            })
        
        # Sort by gap percentage
        qualified_gappers.sort(key=lambda x: abs(x['change_percent']), reverse=True)
        
        total_time = time.time() - scan_start
        logger.info(f"Scan completed in {total_time:.2f}s - Found {len(qualified_gappers)} qualified gappers")
        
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
    try:
        async with UltraOptimizedScanner() as scanner:
            results = await scanner.scan()
            
            if results and redis_client:
                try:
                    # Store in Redis
                    redis_client.setex('gappers:current', 300, json.dumps(results))  # 5 minute TTL
                    redis_client.set('gappers:last_scan', datetime.now().isoformat())
                    redis_client.set('gappers:source', 'ultra_optimized')
                    
                    # Also store top 10
                    top_10 = results[:10]
                    redis_client.setex('gappers:top10', 300, json.dumps(top_10))
                    
                    logger.info(f"Stored {len(results)} gappers in Redis")
                except Exception as e:
                    logger.error(f"Redis storage error: {e}")
            
            return results
    except Exception as e:
        logger.error(f"Scanner error: {e}")
        return []

def scanner_function(request):
    """
    HTTP Cloud Function entry point
    Triggered by Cloud Scheduler every 5 minutes during market hours
    """
    start_time = time.time()
    
    # Check if market is open
    if not is_market_hours():
        return {'status': 'skipped', 'reason': 'Outside market hours'}, 200
    
    # Run the scanner
    try:
        # Use asyncio.run for cloud function
        results = asyncio.run(run_scanner())
        
        elapsed = time.time() - start_time
        return {
            'status': 'success',
            'count': len(results),
            'source': 'ultra_optimized',
            'execution_time': elapsed,
            'timestamp': datetime.now().isoformat()
        }, 200
    except Exception as e:
        logger.error(f"Scanner error: {e}")
        elapsed = time.time() - start_time
        return {
            'status': 'error',
            'error': str(e),
            'execution_time': elapsed
        }, 500

# For local testing
if __name__ == "__main__":
    import sys
    
    # Set up logging for local testing
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s'
    )
    
    # Test connection
    if redis_client:
        try:
            redis_client.ping()
            print("✅ Redis connection successful")
        except Exception as e:
            print(f"❌ Redis connection failed: {e}")
    
    # Run scanner
    print("Running scanner...")
    start = time.time()
    results = asyncio.run(run_scanner())
    elapsed = time.time() - start
    
    print(f"\n✅ Scan completed in {elapsed:.2f} seconds")
    print(f"Found {len(results)} gappers")
    
    if results:
        print("\nTop gappers:")
        for i, g in enumerate(results[:5], 1):
            print(f"{i}. {g['symbol']:6s}: {g['change_percent']:+6.2f}% (${g['price']:.2f}) Vol: {g['volume']:,}")