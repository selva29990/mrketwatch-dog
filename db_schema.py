"""
Single source of truth for all the stocks that is in different status. 
"""

import sqlite3
import logging

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s %(message)s]")
log = logging.getLogger(__name__)

def init_tracked_stocks_table(db_path):
    """
    creates a new tracked stocks list
    """
    conn = sqlite3.connect(db_path)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS tracked_stocks (
                 ticker         TEXT PRIMARY KEY,
                 status         TEXT NOT NULL CHECK(status IN('portfolio', 'watchlist', 'avoid')),
                 score          INTEGER,
                 entry_price    REAL,
                 next_earnings  TEXT,
                 catalyst       TEXT,
                 why            TEXT,
                 alert_level    TEXT CHECK(alert_level IN ('HIGH', 'MEDIUM', 'LOW') OR alert_level IS NULL),
                 source         TEXT NOT NULL DEFAULT 'manual',
                 source_watchlist TEXT,
                 updated_at       TEXT NOT NULL
                 )
    """)
    conn.commit()
    conn.close()
    log.info("tracked_stocks table ready")

def init_discover_items_table(db_path):
    """
    creates dicover items if not exists for S&P 500 earning. 
    """
    conn = sqlite3.connect(db_path)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS discover_items (
                 ticker TEXT NOT NULL,
                 run_date TEXT NOT NULL,
                 name TEXT,
                 sector TEXT, 
                 new_to_radar INTEGER NOT NULL DEFAULT 0,
                 comment TEXT,
                 promoted INTEGER NOT NULL DEFAULT 0,
                 dismissed INTEGER NOT NULL DEFAULT 0,
                 created_At INTEGER NOT NULL DEFAULT 0,
                 PRIMARY KEY (ticker, run_date)
                 )
                 """)
    conn.commit()
    conn.close()
    log.info("Discover_items table ready")
    
def upsert_stock(db_path, ticker, status, **fields):
    """"
    insert or update single stock row. Only overrides fields. 
    """
    from datetime import datetime, timezone

    conn = sqlite3.connect(db_path)
    now = datetime.now(timezone.utc).isoformat()

    allowed = {"score", "entry_price", "next_earnings", "catalyst", "why",
               "comment", "alert_level", "source", "source_watchlist"}
    unknown = set(fields) - allowed

    if unknown:
        raise ValueError(f"Unknown tracked_stocks fields: {unknown}")
    
    existing = conn.execute(
        "SELECT ticker FROM tracked_stocks WHERE ticker = ?", (ticker,)
    ).fetchone()

    if existing:
        set_clause = ", ".join(f"{k} = COALESCE(?, {k})" for k in fields)
        params = list(fields.values()) + [now, status, ticker]
        conn.execute(
            f"UPDATE tracked_stocks SET {set_clause}, updated_at = ?, status = ?"
            f"WHERE ticker =?",
            params,
        )
        log.info(f"Updated tracked_stocks: {ticker} ({status})")
    else:
        cols= ["ticker", "status", "updated_at"] + list(fields.keys())
        vals = [ticker, status, now] + list(fields.values())
        placeholders = ", ".join("?" for _ in vals)
        conn.execute(
            f"INSERT INTO tracked_stocks ({', '.join(cols)}) VALUES ({placeholders})",
            vals,
        )
        log.info(f"Inserted tracked_stocks: {ticker} ({status})")
    conn.commit()
    conn.close()