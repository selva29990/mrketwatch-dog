"""
Pulls two items
1. Company news 
2. earning cal foer the interested tickers. 
"""

import os
import time
import logging
import requests
from datetime import date, timedelta

from config import FINHUB_BASE_URL, NEWS_LOCKBACK_DAYS

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger(__name__)

DELAY_BETWEEN_CALLS_SEC = 1.1

def _get_api_key():
    api_key = os.environ.get("FINNHUB_API_KEY")
    if not api_key:
        log.error("FINHUB API KEY is missing in environment")
        raise EnvironmentError("Missing Finhub api key.")
    return api_key

def fetch_company_news(ticker, days_back=NEWS_LOCKBACK_DAYS):
    """
    ONE Call to get all the tickers company news
    """
    api_key = _get_api_key()
    to_date = date.today()
    from_date = to_date - timedelta(days=days_back)

    url = f"{FINHUB_BASE_URL}/company-news"
    params = {
        "symbol": ticker,
        "from": from_date.isoformat(),
        "to": to_date.isoformat(),
        "token": api_key,
    }

    try:
        response = requests.get(url, params=params, timeout=15)
        response.raise_for_status()
    except requests.RequestException as e:
        log.error(f"News fetch failed for {ticker}: {e}")
        return []
    
    raw_items = response.json()
    news_items = []
    for item  in raw_items:
        news_items.append({
            "ticker": ticker,
            "headline": item.get("headline"),
            "summary": item.get("summary"),
            "source": item.get("source"),
            "url": item.get("url"),
            "datetime": item.get("datetime"),
        })
    log.info(f"{ticker}: Fetched {len(news_items)} news items")
    return news_items

def fetch_earnings_calendar(target_date=None):
    """
    One call to get all the ticker to get the earning calendar for today
    """
    api_key = _get_api_key()
    target_date = target_date or date.today()

    url= f"{FINHUB_BASE_URL}/calendar/earnings"
    params = {
        "from": target_date.isoformat(),
        "to": target_date.isoformat(),
        "token": api_key
    }

    try:
        response = requests.get(url, params=params, timeout=15)
        response.raise_for_status()
    except requests.RequestException as e:
        log.error(f"Earnings calendar fetch failed: {e}")
        return set()
    
    data = response.json()
    earning_today = {item["symbol"] for item in data.get("earningsCalendar", [])}
    log.info(f"{len(earning_today)} tickers report earnings on {target_date.isoformat()}")
    return earning_today

def fetch_news_for_tickers(tickers):
    """
    loops and fetches all the company news from all tickers and returns flat list
    """
    all_news = []
    for ticker in tickers:
        all_news.extend(fetch_company_news(ticker))
        time.sleep(DELAY_BETWEEN_CALLS_SEC)
    return all_news

if __name__ == "__main__":
    # testing with couple of tickers
    test_tickers = ["AAPL", "NVDA"]

    print(f"\n--Earning calendars for today---")
    earning_today = fetch_earnings_calendar()
    print(earning_today if earning_today else "(Non found for today)")

    print(f"\n ---News for {test_tickers}---")
    news = fetch_news_for_tickers(test_tickers)
    print(f"Total news items: {len(news)}")
    if news:
        print("Sample item:", news[0])
