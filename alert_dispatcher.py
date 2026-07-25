"""
Triggers notification to Pushover app for daily news and earnings report for our portfolio tickers. 
"""

import os
import logging
import requests
from config import PUSHOVER_API_URL

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s]  %(message)s")
log = logging.getLogger(__name__)

def send_pushover_alert(message, title="market-watchdog"):
    api_token = os.environ.get("PUSHOVER_API_TOKEN")
    user_key = os.environ.get("PUSHOVER_USER_KEY")

    if not api_token or not user_key:
        log.error("PUSHOVER_API_TOKEN / PUSHOVER_USER_KEY not set in env.")
        return False
    
    payload = {
        "token": api_token,
        "user": user_key,
        "title": title,
        "message": message,
        "html": 1,
    }

    try:
        response = requests.post(PUSHOVER_API_URL, data=payload, timeout=10)
        response.raise_for_status()
        log.info("Pushover alert sent")
        return True
    except requests.RequestException as e:
        log.error(f"Pushover send failed: {e}")
        return False

if __name__ == "__main__":
    # test
    ok = send_pushover_alert("TEST ALERT -- check if this works!")
    print("Send successfully" if ok else "Send failed -- check token/user key and logs above")