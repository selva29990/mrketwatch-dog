import sqlite3
import uuid
import json
from datetime import datetime, timezone

from config import DB_PATH

def _now_iso():
    return datetime.now(timezone.utc).isoformat()

def init_db():
    """create tables if they exist"""
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    #one row per schedulder run 
    cur.execute("""
        CREATE TABLE IF NOT EXISTS pipeline_runs (
            run_id TEXT PRIMARY KEY,
            started_at TEXT NOT NULL,
            finished_at TEXT,
            status TEXT DEFAULT 'RUNNING'
        )
    """)

    #stores single news items
    cur.execute("""
        CREATE TABLE IF NOT EXISTS log_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id TEXT NOT NULL,
            logtracking_id TEXT,
            timestamp TEXT NOT NULL,
            level TEXT NOT NULL,
            ticker TEXT,
            message TEXT NOT NULL,
            extra_json TEXT,
            FOREIGN KEY (run_id) REFERENCES pipeline_runs(run_id)
        )
    """)

    #ONE ROW PER ALERT DECISION - WHY DID i GET THE ALERT / WHY DIDN'T I GET THE ALERT
    cur.execute("""
        CREATE TABLE IF NOT EXISTS alert_decision (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id TEXT NOT NULL,
            logtracking_id TEXT NOT NULL,
            ticker TEXT NOT NULL,
            news_headline TEXT,
            news_source TEXT,
            impact_score TEXT,
            reason TEXT,
            alert_sent INTEGER NOT NULL,
            timestamp TEXT NOT NULL,
            FOREIGN KEY (run_id) REFERENCES pipeline_runs(run_id)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS seen_items(
            item_key TEXT PRIMARY KEY,
            first_seen_at TEXT NOT NULL
        )            
    """)
    
    conn.commit()
    conn.close()

class StockAlertLogger:
    def __init__(self):
        init_db()
        self.run_id = None

    def start_run(self):
        self.run_id = str(uuid.uuid4())
        conn = sqlite3.connect(DB_PATH)
        conn.execute(
            "INSERT INTO pipeline_runs (run_id, started_at) VALUES (?, ?)",
            (self.run_id, _now_iso()),
        )
        conn.commit()
        conn.close()
        self.log("INFO", f"Pipeline run started")
        return self.run_id
    
    def end_run(self, status="SUCCESS"):
        conn = sqlite3.connect(DB_PATH)
        conn.execute(
            "UPDATE pipeline_runs SET finished_at=?, status=? WHERE run_id=?", 
            (_now_iso(), status, self.run_id),
                     )
        conn.commit()
        conn.close()
        self.log("INFO", f"Piepline run finished with status={status}")
    
    def new_logtracking_id(self):
        #create new logtracking id common function
        return str(uuid.uuid4())
    
    def log(self, level, message, ticker=None, logtracking_id=None, extra=None):
        # logging level: INFO, WARNING, ERROR
        if self.run_id is None:
            raise RuntimeError("Call strart_run before start logging")
        conn = sqlite3.connect(DB_PATH)
        conn.execute(
            """INSERT INTO log_events
                (run_id, logtracking_id, timestamp, level, ticker, message, extra_json)
                VALUES (?,?,?,?,?,?,?)
            """,
            (
                self.run_id, 
                logtracking_id, 
                _now_iso(), 
                level, 
                ticker, 
                message, 
                json.dumps(extra) if extra else None,
            ),
        )
        conn.commit()
        conn.close()
        print (f"[{level}] {ticker or ''} {message}")
    
    def record_decision(self, logtracking_id, ticker, headline, source, impact_score, reason, alert_sent):
        #storing the every news item was scored, alerted or not
        conn = sqlite3.connect(DB_PATH)
        conn.execute(
            """INSERT INTO alert_decision 
                (run_id, logtracking_id, ticker, news_headline, news_source, impact_score, reason, alert_sent, timestamp)
                VALUES(?,?,?,?,?,?,?,?, ?)
            """,
            (
                self.run_id, 
                logtracking_id, 
                ticker, 
                headline, 
                source, 
                impact_score, 
                reason, 
                int(alert_sent), 
                _now_iso(),
            ),
        )
        conn.commit()
        conn.close()
    
    def has_been_seen(self, item_key):
        conn = sqlite3.connect(DB_PATH)
        row = conn.execute("SELECT 1 FROM seen_items WHERE item_key = ?", (item_key,)).fetchone()
        conn.close()
        return row is not None
    
    def mark_seen(self, item_key):
        conn = sqlite3.connect(DB_PATH)
        conn.execute(
            "INSERT OR IGNORE INTO seen_items (item_key, first_seen_at) VALUES (?,?)",
            (item_key, _now_iso()),
        )
        conn.commit()
        conn.close()

if __name__ == "__main__":
    logger = StockAlertLogger()
    logger.start_run()
    cid = logger.new_logtracking_id()
    logger.log("INFO", "Self test log entry", ticker="AAPL", logtracking_id=cid)
    logger.record_decision(cid, "AAPL", "Test Headline", "test_Score", "High", "Self-test reason", alert_sent=True)
    logger.end_run("SUCCESS")
    print(f"Self-test complete, DB files created at: {DB_PATH}")