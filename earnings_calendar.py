"""
earnings_calendar.py
get the earning_calendar from sp500 list. 
"""

import sqlite3
import logging
from datetime import date

from config import DB_PATH
from news_fetcher import fetch_earnings_calendar
from sp500_universe import get_sp500_list

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
log = logging.getLogger(__name__)

def get_already_tracked_tickers(db_path):
    conn = sqlite3.connect(db_path)
    rows = conn.execute("SELECT ticker FROM tracked_stocks").fetchall()
    conn.close()
    return {r[0] for r in rows}

def get_sp500_earnings_today(target_date=None):
    """
    Returns list of dicts for S&p 500 companies
    """
    target_date = target_date or date.today()
    reporting_date = fetch_earnings_calendar(target_date)
    sp500 = get_sp500_list()
    already_tracked = get_already_tracked_tickers(DB_PATH)

    results = []
    for company in sp500:
        if company["ticker"] in reporting_date:
            results.append({
                "ticker": company["ticker"],
                "name": company["name"],
                "sector": company["sector"],
                "new_to_radar": company["ticker"] not in already_tracked
            })
    
    new_count = sum(1 for r in results if r["new_to_radar"])
    log.info(f"{len(results)} S&P 500 companies report earnings on {target_date.isoformat()}"
             f"({new_count} new to radar)")
    return results

if __name__ == "__main__":
    results = get_sp500_earnings_today()
    for r in results:
        flag = " [NEW]" if r["new_to_radar"] else ""
        print(f"{r['ticker']} ({r['sector']}) {flag}")