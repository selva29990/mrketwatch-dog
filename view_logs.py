"""
view_logs.py

Purpose (WHY): Quick way to review pipeline history without writing raw
SQL each time -- run history, alert breakdown, and recent errors. Useful
for the Model Evaluation phase (checking false positive rate) and for
day-to-day sanity checks ("did the scheduled run actually fire?").

Usage:
    python view_logs.py                 # full summary
    python view_logs.py --ticker NVDA   # history for one ticker
"""

import sqlite3
import argparse

from config import DB_PATH


def print_recent_runs(n=10):
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute(
        """SELECT run_id, started_at, finished_at, status
           FROM pipeline_runs ORDER BY started_at DESC LIMIT ?""",
        (n,),
    ).fetchall()
    conn.close()

    print(f"\n--- Last {n} pipeline runs ---")
    for run_id, started, finished, status in rows:
        print(f"{started}  ->  {finished or '(still running?)'}  [{status}]  run_id={run_id[:8]}...")


def print_alert_summary():
    conn = sqlite3.connect(DB_PATH)
    counts = conn.execute(
        """SELECT impact_score, COUNT(*), SUM(alert_sent)
           FROM alert_decision GROUP BY impact_score"""
    ).fetchall()
    conn.close()

    print(f"\n--- Alert breakdown (all-time) ---")
    for impact, total, sent in counts:
        print(f"{impact:8s}: {total} scored, {sent} alerted")


def print_recent_alerts(n=15):
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute(
        """SELECT timestamp, ticker, news_headline, reason
           FROM alert_decision WHERE alert_sent = 1
           ORDER BY timestamp DESC LIMIT ?""",
        (n,),
    ).fetchall()
    conn.close()

    print(f"\n--- Last {n} alerts actually sent ---")
    for ts, ticker, headline, reason in rows:
        print(f"[{ts}] {ticker}: {headline}")
        print(f"    Reason: {reason}")


def print_recent_errors(n=10):
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute(
        """SELECT timestamp, ticker, message FROM log_events
           WHERE level = 'ERROR' ORDER BY timestamp DESC LIMIT ?""",
        (n,),
    ).fetchall()
    conn.close()

    print(f"\n--- Last {n} errors ---")
    if not rows:
        print("(none)")
    for ts, ticker, message in rows:
        print(f"[{ts}] {ticker or ''}: {message}")


def print_ticker_history(ticker):
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute(
        """SELECT timestamp, news_headline, impact_score, reason, alert_sent
           FROM alert_decision WHERE ticker = ? ORDER BY timestamp DESC""",
        (ticker.upper(),),
    ).fetchall()
    conn.close()

    print(f"\n--- Full decision history for {ticker.upper()} ---")
    if not rows:
        print("(no records found)")
    for ts, headline, impact, reason, alert_sent in rows:
        flag = "ALERTED" if alert_sent else "suppressed"
        print(f"[{ts}] ({impact}, {flag}) {headline}")
        print(f"    Reason: {reason}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--ticker", help="Show full history for a specific ticker")
    args = parser.parse_args()

    if args.ticker:
        print_ticker_history(args.ticker)
    else:
        print_recent_runs()
        print_alert_summary()
        print_recent_alerts()
        print_recent_errors()