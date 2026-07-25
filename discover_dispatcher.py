"""
Daily market pulse jobs for the S&Pdo stocks. 
python discover_dispatcher.py populate - fill discover items 
python discover_dispatcher.py roster -- morning push to alert who is annoucing result today 
python discover_dispatcher.py summary -- evening push to share the results.
"""

import os
import sys
import sqlite3
import logging
import requests
from datetime import date, datetime, timezone

from config import DB_PATH, FINHUB_BASE_URL
from db_schema import init_discover_items_table
from earnings_calendar import get_sp500_earnings_today
from sp500_universe import get_sp500_list
from alert_dispatcher import send_pushover_alert

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger(__name__)

def populate_discover_items(target_date=None):
    """
    Fetches today's S&P 500 earning roster and upserts into discover_items
    """
    target_date = target_date or date.today()
    run_date_str = target_date.isoformat()
    now = datetime.now(timezone.utc).isoformat()

    roster = get_sp500_earnings_today(target_date)
    conn = sqlite3.connect(DB_PATH)
    count = 0
    for item in roster:
        conn.execute("""
            INSERT INTO discover_items(ticker, run_date, name, sector, new_to_radar, created_at)
            VALUES (?,?,?,?,?,?)
            ON CONFLICT(ticker, run_date) DO UPDATE SET
                new_to_radar = excluded.new_to_radar
        """, (item["ticker"], run_date_str, item["name"], item["sector"],
              int(item["new_to_radar"]), now))
        count +=1
    conn.commit()
    conn.close()

    log.info(f"dsicover roster populated: {count} S&P 500 earning items for {run_date_str}")
    return count

def send_roster_alert(target_date=None):
    """
    Morning Rush: One message listing today's S&p 500 reporters
    no alert on non earning days
    """
    target_date = target_date or date.today()
    roster = get_sp500_earnings_today(target_date)

    if not roster:
        log.info(f"No S&p 500 earnings on {target_date.isoformat()} -- no alert sent")
        return
    
    lines = []
    for item in sorted(roster, key=lambda r: (not r["new_to_radar"], r["ticker"])):
        flag = " [NEW]" if item["new_to_radar"] else ""
        lines.append(f"{item['ticker']}{flag} - {item['name']}")
    
    new_count = sum(1 for r in roster if r["new_to_radar"])
    message = (f"{len(roster)} S&P companies report today "
               f"({new_count} new to your radar):\n\n" + "\n".join(lines))
    
    send_pushover_alert(message, title="Today's S&P 500 Earnings")
    log.info(f"Roster alert sent: {len(roster)} companies, {new_count} new to radar")

def _get_api_key():
    api_key = os.environ.get("FINNHUB_API_KEY")
    if not api_key:
        log.error("FINNHUB_API_KEY is missing in env")
        raise EnvironmentError("Missing Finhub api key")
    return api_key

def fetch_full_earnings_calendar(target_date=None):
    """
    Get the full earning calendar. 
    """
    api_key = _get_api_key()
    target_date = target_date or date.today()

    url = f"{FINHUB_BASE_URL}/calendar/earnings"
    params = {
        "from": target_date.isoformat(),
        "to": target_date.isoformat(),
        "token": api_key,
    }

    try:
        response = requests.get(url, params=params, timeout=15)
        response.raise_for_status()
    except requests.RequestException as e:
        log.error(f"Full earnings calendar fetch failed: {e}")
        return []
    
    return response.json().get("earningsCalendar", [])

def send_results_summary(target_date=None):
    """
    Evening results push: beat/miss summary for today's reporters that S&P500 or in out
    portfolio / watchlist from our etoro account. 
    """
    target_date = target_date or date.today()
    calendar = fetch_full_earnings_calendar(target_date)
def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "populate"
    init_discover_items_table(DB_PATH)

    if mode == "populate":
        populate_discover_items()
    elif mode == "roster":
        populate_discover_items()
        send_roster_alert()
    elif mode == "summary":
        send_results_summary()
    else:
        log.info("Usage: Python discover_dispatcher.py [populate|roster|summary]")
if __name__ == "__main__":
    main()