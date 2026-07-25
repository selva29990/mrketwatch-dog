"""
Replaces excel with real DB as dat source. Get the tickers data from 
tracked_Stocks table. 
"""

import sqlite3
import logging

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger(__name__)

def get_tracked_tickers(db_path):
    """
    Returns list of tracked stocks from portfolio and watchlist
    """
    conn = sqlite3.connect(db_path)
    rows = conn.execute(
        "SELECT ticker FROM tracked_stocks WHERE status IN ('portfolio', 'watchlist') ORDER BY ticker"
    ).fetchall()
    conn.close()
    tickers = [r[0] for r in rows]
    log.info(f"Loaded {len(tickers)} tracked tickers from tracked_Stocks")
    return tickers

def get_ticker_context(db_path, ticker):
    """
    Returns ticker with the fields
    """
    conn = sqlite3.connect(db_path)
    rows = conn.execute(
        "SELECT status, why, score, catalyst FROM tracked_Stocks WHERE ticker = ?", (ticker,)
    ).fetchone()
    conn.close()

    if rows is None:
        return None
    
    return {"status": rows[0], "why": rows[1], "score": rows[2], "catalyst": rows[3]}