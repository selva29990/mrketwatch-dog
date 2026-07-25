"""
pulls the s&p 500 list and triggers the earning alert
"""

import csv
import json
import logging
import requests
from datetime import datetime, timezone, timedelta
from io import StringIO
from config import  SP500_CSV_URL, SP500_CACHE_PATH, SP500_REFRESH_DAYS

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger(__name__)

def cache_is_stale():
    """
    Returns True IF the cache is missing or older than SP500 refresh days
    """
    if not SP500_CACHE_PATH.exists():
        return True
    
    with open(SP500_CACHE_PATH, "r") as f:
        cache = json.load(f)
    
    fetched_at = datetime.fromisoformat(cache["fetched_at"])
    age = datetime.now(timezone.utc) - fetched_at
    return age > timedelta(days=SP500_REFRESH_DAYS)

def _fetch_and_cache():
    """
    Downloads the CSV, parses it, and writes the cache file.
    """
    log.info(f"Fetching S&P 500 list from {SP500_CSV_URL}")
    response = requests.get(SP500_CSV_URL, timeout=30)
    response.raise_for_status()

    reader = csv.DictReader(StringIO(response.text))
    constituents = [
        {
            "ticker": row["Symbol"].strip(),
            "name": row["Security"].strip(),
            "sector": row["GICS Sector"].strip(),
        }
        for row in reader
    ]

    cache = {
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "constituents": constituents
    }

    with open(SP500_CACHE_PATH, "w") as f:
        json.dump(cache, f, indent=2)
    
    log.info(f"Cached {len(constituents)} S&P 500 constituents to {SP500_CACHE_PATH}")
    return constituents

def get_sp500_list(force_refresh=False):
    """Returns list of dicsts of stocks in S&p500"""
    if force_refresh or cache_is_stale():
        return _fetch_and_cache()
    
    with open(SP500_CACHE_PATH, "r") as f:
        cache = json.load(f)
    log.info(f"Using cached S&P 500 list from {cache['fetched_at']} ({len(cache['constituents'])})")
    return cache["constituents"]

if __name__ == "__main__":
    cons = get_sp500_list()
    print(f"Loaded {len(cons)} S&P 500 stocks")
    print("Sample:", cons[:3])


