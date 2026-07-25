import sqlite3
from config import DB_PATH

conn = sqlite3.connect(DB_PATH)
rows = conn.execute("""
    SELECT impact_score, COUNT(*) FROM alert_decision
    WHERE alert_sent=1 AND date(timestamp) = date('now')
    GROUP BY impact_score
""").fetchall()
conn.close()

for impact, count in rows:
    print(impact, count)