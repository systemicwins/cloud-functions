#!/usr/bin/env python3
"""Check Redis cache for gappers"""

import redis
import json
from datetime import datetime

# Connect to Redis
redis_client = redis.Redis(
    host='10.202.184.27', 
    port=6379, 
    decode_responses=True,
    socket_connect_timeout=5,
    socket_timeout=5
)

try:
    # Test connection
    redis_client.ping()
    print("✅ Redis connected successfully\n")
    
    # Check for gappers
    current_gappers = redis_client.get('gappers:current')
    if current_gappers:
        gappers = json.loads(current_gappers)
        print(f"Found {len(gappers)} gappers in cache:")
        for g in gappers:
            print(f"  {g['symbol']}: {g['change_percent']:+.2f}% @ ${g['price']:.2f}")
    else:
        print("No gappers in cache (gappers:current)")
    
    # Check top 10
    top10 = redis_client.get('gappers:top10')
    if top10:
        top = json.loads(top10)
        print(f"\nTop 10 has {len(top)} entries")
    
    # Check last scan time
    last_scan = redis_client.get('gappers:last_scan')
    if last_scan:
        print(f"\nLast scan: {last_scan}")
    
    # Check source
    source = redis_client.get('gappers:source')
    if source:
        print(f"Source: {source}")
        
    # Check for any ownership data cached
    print("\nChecking for cached ownership data...")
    keys = redis_client.keys('*:*')
    ownership_keys = [k for k in keys if k.startswith(('inst:', 'insider:', 'outstanding:'))]
    if ownership_keys:
        print(f"Found {len(ownership_keys)} cached ownership entries")
        # Show a few examples
        for key in ownership_keys[:5]:
            value = redis_client.get(key)
            ttl = redis_client.ttl(key)
            print(f"  {key} = {value} (TTL: {ttl}s)")
    else:
        print("No cached ownership data")
        
except redis.ConnectionError as e:
    print(f"❌ Redis connection failed: {e}")
except Exception as e:
    print(f"Error: {e}")