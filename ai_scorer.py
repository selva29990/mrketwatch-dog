"""
This is model development with prompt input. The local LLM will help to classify to establish. 
OUPUT: {"impact": "HIGH|MEDIUM|LOW", "reason": "....."}
"""

import json
import logging
import requests

from config import OLLAMA_HOST, OLLAMA_MODEL
from prompts_examples import FEW_SHOT_EXAMPLES, SYSTEM_INSTRUCTIONS

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger(__name__)


PROMPT_INSTRUCTIONS_EXAMPLE = """You are a financial news impact classifier for a personal investor's stock alert system.
Given a stock ticker, the investor's own conviction notes, and a recent news item, classify the news impact as exactly one of: HIGH, MEDIUM, LOW.

HIGH = directly changes the investment thesis (earnings beat/miss, M&A, guidance change, major contract, regulatory action)
MEDIUM = relevant but not thesis-changing (analyst rating change, minor product news, sector commentary)
LOW = routine mention, opinion piece, or no new information

Respond with ONLY a JSON object, no other text, no markdown formatting:
{"impact": "HIGH|MEDIUM_HIGH|MEDIUM|LOW", "reason": "one short sentence"}
"""

def build_prompt(ticker_context, news_item):
    """
    ticker_context: dict from excel_reader.get_ticker_context()
    news_item: dict from news_fetcher
    """

    if ticker_context:
        why = ticker_context.get("why") or "No specifix notes recorded."
        status = ticker_context.get("status")
    else:
        why = "Not specifically tracker -- genral market news"
        status = "UNTRACKED"
    
    prompt = f"""{SYSTEM_INSTRUCTIONS} 
    {FEW_SHOT_EXAMPLES}
        Now classsify this one: 
        Ticker: {news_item.get('ticker')}
        Status: {status}
        Investor's conviction: {why}
        News headline: {news_item.get('headline', '')}
        News summary: {news_item.get('summary', '')}
        Answer: """
    return prompt


def score_news_item(ticker_context, news_item):
    """
    Calls local Ollama with the built prompt. Returns impact
    """
    prompt = build_prompt(ticker_context, news_item)

    payload = {
        "model": OLLAMA_MODEL,
        "prompt": prompt,
        "stream": False,
        "format": "json",
        "options": {"temperature": 0.1}, # hope the low temp gives consistant classfication
    }

    try:
        response = requests.post(f"{OLLAMA_HOST}/api/generate", json=payload, timeout=120)
        response.raise_for_status()
    except requests.RequestException as e:
        log.error(f"Ollama call failed for {news_item.get('ticker')}: {e}")
        return {"impact": "LOW", "reason": "Scoring failed (Ollama model unreachable) -- defaulted to low"}
    
    raw_output = response.json().get("response", "")

    try:
        parsed = json.loads(raw_output)
        impact = str(parsed.get("impact", "LOW")).upper()
        if impact == "MEDIUM_HIGH":
            log.warning(f"Model returned retried 'MEDIUM_HIGH' for {news_item.get('ticker')} -- folding into High")
            impact = "HIGH"

        if impact not in ("HIGH", "MEDIUM", "LOW"):
            log.warning(f"Unexpected impact value '{impact}' for {news_item.get('ticker')} -- default to LOW")
            impact = "LOW"
        reason = parsed.get("reason", "")
        return {"impact": impact, "reason": reason}
    except json.JSONDecodeError:
        log.warning(f"Could not parse LLM output as JSON for {news_item.get('ticker')}: {raw_output[:200]}")
        return {"impact": "LOW", "reason": "Could not parse model output -- Defaults to Low"}

if __name__ == "__main__":
    from excel_reader import load_portfolio, get_ticker_context

    portfolio = load_portfolio()
    sample_ticker = "NVDA" if "NVDA" in portfolio["holdings"] else next(iter(portfolio["holdings"]))
    ctx = get_ticker_context(portfolio, sample_ticker)

    test_news = {
        "ticker": sample_ticker,
        "headline": f"{sample_ticker} beats earnings estimates, raises full-year guidance",
        "summary": f"{sample_ticker} reported results above analyst expectations and raised forward guidance.",
    }

    print(f"\nTicker Context: {ctx}")
    result  = score_news_item(ctx, test_news)
    print(f"\nScoring result: {result}")