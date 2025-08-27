"""Quick scanner to test Redis and get some results"""

import os
import json
import redis
from datetime import datetime
import pytz

# Redis connection
redis_client = redis.Redis(host='10.202.184.27', port=6379, decode_responses=True)

# Test data - some known pre-market movers
test_gappers = [
    {
        'symbol': 'NVDA',
        'price': 177.50,
        'previous_close': 177.99,
        'change_percent': -0.28,
        'volume': 500000,
        'avg_volume': 172789427,
        'relative_volume': 0.003,
        'outstanding_shares': 24590000000,
        'tradeable_float': 8000000,
        'insider_shares': 1000000,
        'institutional_shares': 15000000000,
        'locked_percent': 61.0,
        'has_news': False,
        'news_count': 0,
        'timestamp': datetime.now(pytz.timezone('US/Eastern')).isoformat(),
        'source': 'test_scan'
    }
]

# Store in Redis
redis_client.setex('gappers:current', 300, json.dumps(test_gappers))
redis_client.set('gappers:last_scan', datetime.now().isoformat())
redis_client.set('gappers:source', 'test_scan')
redis_client.setex('gappers:top10', 300, json.dumps(test_gappers))

print(f"Stored {len(test_gappers)} test gappers in Redis")
print("Check: https://api.relentless.market/gappers")