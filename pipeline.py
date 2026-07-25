"""
Pipelines for data generation phase. - Orchestration loop
1. Load the tracked tickers
2. check today's earnings calenmdar for thise tickers. 
3. Fetch recent news for those tickers. 
4. Score each news with LLM running local, 
5. Log every decision to SQLite. 
"""

import logging
import time

from news_fetcher import fetch_news_for_tickers, fetch_earnings_calendar
from ai_scorer import score_news_item
from db_logger import StockAlertLogger
from alert_dispatcher import send_pushover_alert 
from datetime import date
from config import DB_PATH
from tracked_stocks_reader import get_tracked_tickers, get_ticker_context

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger(__name__)
TEST_LIMIT = None
ALERT_ON_IMPACT = {"HIGH"}

def run_pipeline():
    start_time = time.time()
    logger = StockAlertLogger()
    logger.start_run()

    try:
        tracked_tickers = get_tracked_tickers(DB_PATH)

        if TEST_LIMIT:
            tracked_tickers = tracked_tickers[:TEST_LIMIT]
            logger.log("INFO", f"TEST_LIMIT active -- restricitng to {TEST_LIMIT} tickers")
        logger.log("INFO", f"Tracking {len(tracked_tickers)} tickers this run")

        #---Get earning info
        earning_today = fetch_earnings_calendar()
        tickers_reporting_today = [t for t in tracked_tickers if t in earning_today]
        for ticker in tickers_reporting_today:
            earnings_key = f"EARNINGS: {ticker}:{date.today().isoformat()}"
            if logger.has_been_seen(earnings_key):
                continue
            logger.mark_seen(earnings_key)
            it_id = logger.new_logtracking_id()
            logger.log("INFO", "Earning day today", ticker=ticker, logtracking_id=it_id)
            logger.record_decision(
                it_id, ticker, headline="Results day today", source="earnings_calendar", impact_score="HIGH", reason="Scheduled earning report today.", alert_sent=True
            )
            print(f"\n[ALERT] {ticker}: Reports earnings TODAY.")
            send_pushover_alert(f"{ticker}: Report earnings TODAY.", title="Earnings Day")
        
        #---News Fetch + Scoring
        news_item = fetch_news_for_tickers(tracked_tickers)
        logger.log("INFO", f"Fetched {len(news_item)} total news items")

        alerts_fired = 0
        for item in news_item:
            item_key = item.get("url") or f"{item['ticker']}:{item.get('headline')}"
            if logger.has_been_seen(item_key):
                continue
            logger.mark_seen(item_key)

            it_id = logger.new_logtracking_id()
            ticker= item["ticker"]
            ctx = get_ticker_context(DB_PATH, ticker)

            result = score_news_item(ctx, item)
            impact = result["impact"]
            reason = result["reason"]

            alert_sent = impact in ALERT_ON_IMPACT
            logger.log(
                "INFO", f"Scored {impact}: {item.get('headline', '')[:160]}",
                ticker=ticker, logtracking_id=it_id, extra={"reason": reason},
            )
            logger.record_decision(
                it_id, ticker, headline=item.get("headline"), source=item.get("source"),
                impact_score=impact, reason=reason, alert_sent=alert_sent,
            )

            if alert_sent:
                alerts_fired += 1
                print(f"\n[ALERT] {ticker} ({impact}): {item.get('headline')}")
                print(f"     Reason: {reason}")
                send_pushover_alert(   f"{ticker} ({impact}): {item.get('headline')}\n{reason}\n<a href=\"{item.get('url')}\">Read more..</a>",
    title=f"{ticker} Alert")
        
        logger.log("INFO", f"Run complete: {alerts_fired} alerts fired out of {len(news_item)} news items")
        logger.end_run("SUCCESS")

        print(f"\n---Run Summary---")
        print(f"Tracked tickers: {len(tracked_tickers)}")
        print(f"Earnings today: {len(tickers_reporting_today)}")
        print(f"Alerts fired: {alerts_fired}")

        elapsed = time.time() - start_time
        print(f"Elapsed: {elapsed:.1f} sec for {len(tracked_tickers)} tickers")
        if tracked_tickers:
            per_ticker = elapsed / len(tracked_tickers)
            print(f"Estimated full run (188 tickers): :{per_ticker * 188 / 60:.1f} min")
    except Exception as e:
        log.error(f"Pipeline run failed: {e}")
        logger.log("ERROR", f"Pipeline run failed: {e}")
        logger.end_run("FAILED")
        raise

if __name__ == "__main__":
    run_pipeline()
