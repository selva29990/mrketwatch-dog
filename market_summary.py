"""
Daily macro / market wide digest per region, it's seperate from ticker specific alerts. 
Uses google news RSS

how to use: 
python market_summary.py KR SG CN US

called by Windwos task scheduler. 
"""

import sys
import logging
import requests
import feedparser

from config import OLLAMA_HOST, OLLAMA_MODEL
from alert_dispatcher import send_pushover_alert
from app_contants import REGIONS, MAX_HEADLINES

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger(__name__)

def fetch_region_headlines(region_code):
    region = REGIONS[region_code]
    url = (
        f"https://news.google.com/rss/search?q={region['query']}"
        f"&hl={region['hl']}&gl={region['gl']}&ceid={region['ceid']}"
    )
    try: 
        response = requests.get(url, timeout=15)
        response.raise_for_status()
    except requests.RequestException as e:
        log.error(f"RSS fetch failed for {region['name']}: {e}")
        return []
    
    feed = feedparser.parse(response.content)
    headlines = [entry.title for entry in feed.entries[:MAX_HEADLINES]]

    if not headlines:
        log.warn(f"No headlines found for {region['name']} -- feed may be empty / restricted")
    
    log.info(f"{region['name']}: fected {len(headlines)} headlines")
    return headlines

def summarize_headline(region_name, headlines):
    if not headlines:
        return f"No headlines available for {region_name} today."
    
    headline_list = "\n".join(f"- {h}" for h in headlines)
    prompt = f"""You are a financial market analyst writing an end-of-day closing recap.
        Below are today's top headlines for the {region_name} stock market at close.

        Write:
        1. A 2-3 sentence recap of how the session went (overall mood, standout sectors/stocks, major drivers)
        2. A "Key Takeaways:" section with exactly 2-3 short bullet points -- the most important, actionable things an investor should know from today

        Keep it concise and conversational, no fluff. Plain text only, no markdown headers.

        Headlines:
        {headline_list}

        Recap:"""
    
    payload = {
        "model": OLLAMA_MODEL,
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": 0.3} #creative level less to keep it accurate and conservative
    } 
    try:
        response = requests.post(f"{OLLAMA_HOST}/api/generate", json=payload, timeout=120)
        response.raise_for_status()
        return response.json().get("response", "").strip()
    except requests.RequestException as e:
        log.error(f"Ollama summarizatrion failed for {region_name}: {e}")
        return f"(Summary unavailable -- {len(headlines)} headlines fetched but summarization failed.)"
    
def run_region(region_code):
    region = REGIONS[region_code]
    headlines = fetch_region_headlines(region_code)
    summary = summarize_headline(region["name"], headlines)

    message = summary + "\n\nTop headlines:\n" + "\n".join(f"- {h}" for h in headlines[:5])
    send_pushover_alert(message, title=f"{region['name']} Market Close")
    log.info(f"Sent digest for {region['name']}")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: Python market_summary.py <REGION_CODE>")
        print(f"Valid codes: {', '.join(REGIONS.keys())}")
        sys.exit(1)
    
    for code in sys.argv[1:]:
        code = code.upper()
        if code not in REGIONS:
            print(f"Unknown region code: '{code}', skipping")
            continue
        run_region(code)


