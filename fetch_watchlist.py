"""
Helps to pull the stocks list from eToro account watch list
"""

import os
import uuid
import logging
import requests
import sqlite3

from config import DB_PATH, WATCHLISTS_ENDPOINT
from db_schema import init_tracked_stocks_table, upsert_stock

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s %(message)s]")
log = logging.getLogger(__name__)

def fetch_raw_Watchlist():
    api_key = os.environ.get("ETORO_API_KEY")
    user_key = os.environ.get("ETORO_USER_KEY")

    if not api_key or not user_key:
        log.error("ETORO API keys are not set in environment")
        raise EnvironmentError("Missing API credentials")
    
    headers = {
        "x-api-key": api_key,
        "x-user-key": user_key,
        "x-request-id": str(uuid.uuid4()),
        "Accept": "application/json",
    }

    params = {
        "ensureBuiltinWatchlists": "true",
        "addRelatedAssets": "false",
        "itemsPerPageForSingle": 1000
    }

    log.info(f"Caling {WATCHLISTS_ENDPOINT}")
    res = requests.get(WATCHLISTS_ENDPOINT, headers=headers, params=params, timeout=30)
    res.raise_for_status()
    log.info(f"Status code: {res.status_code}")
    return res.json()

def get_current_status(db_path, ticker):
    """
    Portffolio staus is the priority. before upserting the ticker, we check if it's
    already tracked as 'Portfolio'
    """
    conn = sqlite3.connect(db_path)
    row = conn.execute(
        "SELECT status FROM tracked_stocks WHERE ticker = ?", (ticker,)
    ).fetchone()
    conn.close()
    return row[0] if row else None

def parse_and_upsert(watchlist_res):
    """
    walks every watchlist from ttrading account and insert into tracked_stocks if they are not exist. 
    """    

    inserted, skipped_portfolio, unresolved = 0,0,0

    for wl in watchlist_res.get("watchlists", []):
        wl_name = wl.get("name", "Unnamed")
        for item in wl.get("items", []):
            if item.get("itemType") != "Instrument":
                continue

            market = item.get("market") or {}
            ticker = market.get("symbolName")

            if not ticker:
                unresolved += 1
                log.warning(f"No symbolName for itemId={item.get('itemId')} in '{wl_name}' --skipping") 
                continue

            current_Status = get_current_status(DB_PATH, ticker)
            if current_Status in ("portfolio", "avoid"):
                skipped_portfolio += 1
                log.info(f"{ticker} already status='portfolio' -- not demoting to watchlist")
                continue

            upsert_stock(
                DB_PATH,
                ticker=ticker,
                status="watchlist",
                source="etoro",
                source_watchlist=wl_name,
            )
            inserted +=1
        log.info(f"Watchlist sync complete: {inserted} upserted, "
                 f"{skipped_portfolio} skipped (already portfolio),"
                 f"{unresolved} unresolved (no symbolName)")
        
        
def main():
    init_tracked_stocks_table(DB_PATH)
    data = fetch_raw_Watchlist()
    parse_and_upsert(data)

if __name__ == "__main__":
    main()