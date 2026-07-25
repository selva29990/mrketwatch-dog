"""
App dashboard. Loads /discover endpoint to get the S&P500 earnings triage
"""

import sqlite3
import logging
from datetime import datetime, timezone
from flask import Flask, render_template_string, request, redirect, url_for

from config import DB_PATH
from db_schema import init_tracked_stocks_table, init_discover_items_table, upsert_stock

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s %(message)s]")
log = logging.getLogger(__name__)

app = Flask(__name__)
BUY_NOW_THRESHOLD = 80  # WHY: "Buy Now" is a computed view (score >= threshold), not a stored status

NAV_HTML = """
<div style="margin-bottom:20px; padding-bottom:12px; border-bottom:1px solid #ddd;">
    <a href="/stocks" style="margin-right:16px; font-weight:600; color:#2563eb; text-decoration:none;">Stocks</a>
    <a href="/discover" style="font-weight:600; color:#2563eb; text-decoration:none;">Discover</a>
</div>
"""
def get_current_status(ticker):
    conn = sqlite3.connect(DB_PATH)
    row = conn.execute("SELECT status FROM tracked_stocks WHERE ticker=?", (ticker,)).fetchone()
    conn.close()
    return row[0] if row else None

DISCOVER_TEMPLATE = """
<!DOCTYPE HTML>
<HTML>
<HEAD>
<style>
    body { font-family: -apple-system, Arial, sans-serif; background: #f5f6f8; margin: 0; padding: 24px; }
    h1 { font-size: 22px; color: #1a1a2e; }
    .subtitle { color: #666; margin-bottom: 24px; }
    .card { background: white; border-radius: 8px; padding: 16px 20px; margin-bottom: 12px;
            box-shadow: 0 1px 3px rgba(0,0,0,0.08); display: flex; justify-content: space-between; align-items: flex-start; gap: 16px; }
    .card-main { flex: 1; }
    .ticker-row { display: flex; align-items: center; gap: 10px; margin-bottom: 4px; }
    .ticker { font-size: 18px; font-weight: 700; color: #1a1a2e; }
    .badge-new { background: #ffedd5; color: #c2410c; font-size: 11px; font-weight: 600;
                 padding: 2px 8px; border-radius: 10px; }
    .sector { color: #888; font-size: 13px; }
    .comment-form { margin-top: 10px; }
    .comment-form input[type=text] { width: 320px; padding: 6px 8px; border: 1px solid #ddd; border-radius: 4px; }
    .actions { display: flex; flex-direction: column; gap: 6px; min-width: 110px; }
    button { padding: 6px 12px; border: none; border-radius: 4px; cursor: pointer; font-size: 13px; }
    .btn-promote { background: #16a34a; color: white; }
    .btn-dismiss { background: #e5e7eb; color: #444; }
    .btn-save { background: #2563eb; color: white; margin-left: 6px; }
    .empty { color: #888; padding: 40px; text-align: center; }
</style>
</HEAD>
<BODY>
    <H1>Discover - S&P 500 Earnings today</H1>
    <div class="subtitle">{{items | length}} companies reporting, sorted new-to-radar first</div>
    {% if not items %}
        <div class="empty>Np S&P 500 earninings today.</div>
    {% endif %}
    {% for item in items %}
        <div class="card">
        <div class="card-main">
            <div class="ticker-row">
                <span class="ticker">{{ item.ticker }}</span>
                {% if item.new_to_radar %}<span class="badge-new">NEW TO RADAR</span>{% endif %}
                <span class="sector">{{ item.name }} · {{ item.sector }}</span>
            </div>
            <form class="comment-form" method="post" action="{{ url_for('comment_discover_item', ticker=item.ticker, run_date=item.run_date) }}">
                <input type="text" name="comment" placeholder="Add your notes..." value="{{ item.comment or '' }}">
                <button type="submit" class="btn-save">Save</button>
            </form>
        </div>
        <div class="actions">
            <form method="post" action="{{ url_for('promote_discover_item', ticker=item.ticker, run_date=item.run_date) }}">
                <button type="submit" class="btn-promote">+ Add to Watchlist</button>
            </form>
            <form method="post" action="{{ url_for('dismiss_discover_item', ticker=item.ticker, run_date=item.run_date) }}">
                <button type="submit" class="btn-dismiss">Dismiss</button>
            </form>
        </div>
    </div>
    {% endfor %}
</BODY>
</HTML>
"""

@app.route("/discover")
def discover():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    rows = conn.execute("""
        SELECT ticker, run_date, name, sector, new_to_radar, comment
        FROM discover_items
        WHERE promoted = 0 AND dismissed = 0
        ORDER BY new_to_radar DESC, ticker ASC
    """).fetchall()
    conn.close()

    items = [dict(r) for r in rows]
    return render_template_string(DISCOVER_TEMPLATE, items=items)

@app.route("/discover/<ticker>/<run_date>/comment", methods=["POST"])
def comment_discover_item(ticker, run_date):
    comment = request.form.get("comment", "").strip()
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        "UPDATE discover_items SET comment = ? WHERE ticker = ? AND run_date = ?",
        (comment, ticker, run_date),
    )
    conn.commit()
    conn.close()
    log.info(f"Comment saved for {ticker} ({run_date})")
    return redirect(url_for("discover"))

@app.route("/discover/<ticker>/<run_date>/promote", methods=["POST"])
def promote_discover_item(ticker, run_date):
    current_status = get_current_status(ticker)

    if current_status not in ("portfolio", "avoid"):
        conn = sqlite3.connect(DB_PATH)
        comment = conn.execute(
            "SELECT comment FROM discover_items WHERE ticker = ? AND run_date = ?", (ticker, run_date)
        ).fetchone()
        conn.close()

        why = comment[0] if comment and comment[0] else f"Promoted from Discover on {run_date}"
        upsert_stock(DB_PATH, ticker=ticker, status="watchlist", source="disover", why=why)
        log.info(f"{ticker} promoted to watchlist from discover")
    else:
        log.info(f"{ticker} already status='{current_status}' -- not changing tracked_Stocks")
    
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        "UPDATE discover_items SET promoted = 1 WHERE ticker = ? AND run_date=?", (ticker, run_date)
    )
    conn.commit()
    conn.close()
    return redirect(url_for("discover"))

@app.route("/discover/<ticker>/<run_date>/dismiss", methods=["POST"])
def dismiss_discover_item(ticker, run_date):
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        "UPDATE discover_items SET dismissed = 1 WHERE ticker = ? AND run_date = ?", (ticker,
run_date)
    )
    conn.commit()
    conn.close()
    log.info(f"{ticker} ({run_date}) dismissed from Discover")
    return redirect(url_for("discover"))

STOCKS_TEMPLATE = """
<!DOCTYPE HTML>
<html>
<head>
<title>Stocks - Market Watchdog</title>
<style>
    body { font-family: -apple-system, Arial, sans-serif; background: #f5f6f8; margin: 0; padding: 24px; }
    h1 { font-size: 22px; color: #1a1a2e; }
    .filters { margin-bottom: 20px; }
    .filters a { display: inline-block; padding: 6px 14px; margin-right: 8px; border-radius: 16px;
                 text-decoration: none; font-size: 14px; color: #444; background: #e5e7eb; }
    .filters a.active { background: #2563eb; color: white; }
    table { width: 100%; border-collapse: collapse; background: white; border-radius: 8px;
            box-shadow: 0 1px 3px rgba(0,0,0,0.08); overflow: hidden; }
    th, td { text-align: left; padding: 10px 14px; border-bottom: 1px solid #f0f0f0; font-size: 14px; }
    th { background: #fafafa; color: #666; font-weight: 600; }
    .ticker-link { font-weight: 700; color: #2563eb; text-decoration: none; }
    .status-portfolio { color: #16a34a; font-weight: 600; }
    .status-watchlist { color: #2563eb; }
    .status-avoid { color: #dc2626; }
    .buy-now-badge { background: #dcfce7; color: #15803d; font-size: 11px; font-weight: 700;
                     padding: 2px 8px; border-radius: 10px; margin-left: 6px; }
    select, input[type=text] { padding: 4px 6px; border: 1px solid #ddd; border-radius: 4px; font-size: 13px; }
    input[type=text] { width: 200px; }
    button { padding: 4px 10px; border: none; border-radius: 4px; cursor: pointer; font-size: 12px;
             background: #2563eb; color: white; }
    .count { color: #888; font-size: 13px; margin-bottom: 12px; }
</style>
</head>
<body>
""" + NAV_HTML + """
    <h1>Tracked Stocks</h1>
    <div class="filters">
        {% for f in ["all", "portfolio", "watchlist", "avoid", "buy_now"] %}
        <a href="{{ url_for('stocks', filter=f) }}" class="{{ 'active' if current_filter == f else '' }}">
            {{ {"all": "All", "portfolio": "Portfolio", "watchlist": "Watchlist",
                "avoid": "Avoid", "buy_now": "Buy Now"}[f] }}
        </a>
        {% endfor %}
    </div>
    <div class="count">{{ stocks|length }} stocks</div>
    <table>
        <tr><th>Ticker</th><th>Status</th><th>Score</th><th>Entry</th><th>Alert Level</th><th>Comment</th></tr>
        {% for s in stocks %}
        <tr>
            <td>
                <a class="ticker-link" href="{{ url_for('stock_detail', ticker=s.ticker) }}">{{ s.ticker }}</a>
                {% if s.score and s.score >= buy_now_threshold %}<span class="buy-now-badge">BUY NOW</span>{% endif %}
            </td>
            <td class="status-{{ s.status }}">{{ s.status }}</td>
            <td>{{ s.score if s.score is not none else "—" }}</td>
            <td>{{ s.entry_price if s.entry_price is not none else "—" }}</td>
            <td>
                <form method="post" action="{{ url_for('update_stock', ticker=s.ticker) }}" style="display:inline;">
                    <select name="alert_level" onchange="this.form.submit()">
                        <option value="" {{ 'selected' if not s.alert_level }}>default</option>
                        {% for lvl in ["HIGH", "MEDIUM", "LOW"] %}
                        <option value="{{ lvl }}" {{ 'selected' if s.alert_level == lvl }}>{{ lvl }}</option>
                        {% endfor %}
                    </select>
                </form>
            </td>
            <td>
                <form method="post" action="{{ url_for('update_stock', ticker=s.ticker) }}">
                    <input type="text" name="comment" value="{{ s.comment or '' }}" placeholder="notes...">
                    <button type="submit">Save</button>
                </form>
            </td>
        </tr>
        {% endfor %}
    </table>
</body>
</html>
"""

STOCK_DETAIL_TEMPLATE = """
<!doctype html>
<html>
<head>
<title>{{ stock.ticker }} - Market Watchdog</title>
<style>
    body { font-family: -apple-system, Arial, sans-serif; background: #f5f6f8; margin: 0; padding: 24px; }
    h1 { font-size: 24px; color: #1a1a2e; margin-bottom: 4px; }
    .meta { color: #666; margin-bottom: 20px; }
    .panel { background: white; border-radius: 8px; padding: 16px 20px; margin-bottom: 16px;
             box-shadow: 0 1px 3px rgba(0,0,0,0.08); }
    .panel h2 { font-size: 16px; margin-top: 0; color: #1a1a2e; }
    .field { margin-bottom: 8px; font-size: 14px; }
    .field b { color: #555; }
    textarea { width: 100%; min-height: 60px; padding: 8px; border: 1px solid #ddd; border-radius: 4px;
               font-family: inherit; font-size: 14px; box-sizing: border-box; }
    button { padding: 6px 14px; border: none; border-radius: 4px; cursor: pointer;
             background: #2563eb; color: white; margin-top: 8px; }
    .news-item { padding: 10px 0; border-bottom: 1px solid #f0f0f0; font-size: 14px; }
    .news-item:last-child { border-bottom: none; }
    .impact { font-size: 11px; font-weight: 700; padding: 2px 8px; border-radius: 10px; margin-right: 8px; }
    .impact-HIGH { background: #fee2e2; color: #b91c1c; }
    .impact-MEDIUM { background: #fef3c7; color: #b45309; }
    .impact-MEDIUM_HIGH { background: #fef3c7; color: #b45309; }
    .impact-LOW { background: #e5e7eb; color: #555; }
    .news-meta { color: #999; font-size: 12px; margin-top: 2px; }
    .reason { color: #666; font-size: 13px; margin-top: 2px; }
    .back { color: #2563eb; text-decoration: none; font-size: 14px; }
    .empty { color: #888; padding: 12px 0; }
</style>
</head>
<body>
""" + NAV_HTML + """
    <a class="back" href="{{ url_for('stocks') }}">&larr; Back to stocks</a>
    <h1>{{ stock.ticker }}</h1>
    <div class="meta">
        <span class="status-{{ stock.status }}">{{ stock.status }}</span>
        {% if stock.score is not none %} · Score: {{ stock.score }}{% endif %}
        {% if stock.entry_price is not none %} · Entry: {{ stock.entry_price }}{% endif %}
        {% if stock.source_watchlist %} · eToro list: {{ stock.source_watchlist }}{% endif %}
    </div>

    <div class="panel">
        <h2>Thesis</h2>
        {% if stock.catalyst %}<div class="field"><b>Catalyst:</b> {{ stock.catalyst }}</div>{% endif %}
        {% if stock.why %}<div class="field"><b>Why:</b> {{ stock.why }}</div>{% endif %}
        {% if stock.next_earnings %}<div class="field"><b>Next earnings:</b> {{ stock.next_earnings }}</div>{% endif %}
        {% if not stock.catalyst and not stock.why and not stock.next_earnings %}
        <div class="empty">No thesis recorded yet.</div>
        {% endif %}
    </div>

    <div class="panel">
        <h2>My Notes</h2>
        <form method="post" action="{{ url_for('update_stock', ticker=stock.ticker) }}">
            <textarea name="comment" placeholder="Your ongoing notes on this stock...">{{ stock.comment or '' }}</textarea>
            <input type="hidden" name="from_detail" value="1">
            <button type="submit">Save Notes</button>
        </form>
    </div>

    <div class="panel">
        <h2>News History ({{ news|length }})</h2>
        {% if not news %}<div class="empty">No scored news yet for this ticker.</div>{% endif %}
        {% for n in news %}
        <div class="news-item">
            <span class="impact impact-{{ n.impact_score }}">{{ n.impact_score }}</span>
            {{ n.news_headline }}
            <div class="reason">{{ n.reason }}</div>
            <div class="news-meta">{{ n.news_source }} · {{ n.timestamp[:16] }} · {{ "alerted" if n.alert_sent else "not alerted" }}</div>
        </div>
        {% endfor %}
    </div>
</body>
</html>
"""

@app.route("/stocks")
def stocks():
    current_filter = request.args.get("filter", "all")
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row

    base = "SELECT ticker, status, score, entry_price, alert_level, comment FROM tracked_stocks"
    if current_filter in ("portfolio", "watchlist", "avoid"):
        rows = conn.execute(
            base + " WHERE status = ? ORDER BY ticker", (current_filter,)).fetchall()
    elif current_filter == "buy_now":
        rows = conn.execute(
            base + " WHERE score >= ? AND status IN ('portfolio', 'watchlist') ORDER BY score DESC",
            (BUY_NOW_THRESHOLD,),
        ).fetchall()
    else:
        rows = conn.execute(base + " ORDER BY status, ticker").fetchall()
    conn.close()

    return render_template_string(
        STOCKS_TEMPLATE,
        stocks=[dict(r) for r in rows],
        current_filter=current_filter,
        buy_now_threshold = BUY_NOW_THRESHOLD,
    )

@app.route("/stocks/<ticker>")
def stock_detail(ticker):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    stock = conn.execute("SELECT * FROM tracked_stocks WHERE ticker = ?", (ticker,)).fetchone()

    if stock is None:
        conn.close()
        return f"Ticker {ticker} not traccked.", 404
    
    news = conn.execute("""
        SELECT news_headline, news_source, impact_score, reason, alert_sent, timestamp
        FROM alert_decision WHERE ticker = ?
        ORDER BY timestamp DESC LIMIT 50
    """, (ticker,)).fetchall()
    conn.close()
    return render_template_string(
        STOCK_DETAIL_TEMPLATE,
        stock=dict(stock),
        news=[dict(n) for n in news]
    )

@app.route("/stocks/<ticker>/update", methods=["POST"])
def update_stock(ticker):
    conn = sqlite3.connect(DB_PATH)

    if "alert_level" in request.form:
        level = request.form["alert_level"] or None
        conn.execute("UPDATE tracked_stocks SET alert_level = ? WHERE ticker = ?", (level, ticker))
        log.info(f"{ticker}: Alert level set to {level}")
    
    if "comment" in request.form:
        comment = request.form["comment"] or None
        conn.execute("UPDATE tracked_stocks SET comment = ? WHERE ticker = ?", (comment, ticker))
        log.info(f"{ticker}: comment updated succesfully !")
    
    conn.commit()
    conn.close()

    if request.form.get("form_detail"):
        return redirect(url_for("stock_detail", ticker=ticker))
    return redirect(url_for("stocks"))
    
if __name__ == "__main__":
    init_tracked_stocks_table(DB_PATH)
    init_discover_items_table(DB_PATH)
    app.run(host="0.0.0.0", debug=True, port=5000)