"""
Get portfolio from the eToro one source of truth, calls the endpoint directly to get the data
"""

import os
import uuid
import json
import logging
import requests

from config import DB_PATH, AGGREGATE_PORTFOLIO_ENDPOINT, INSTRUMENT_MAPPING_PATH
from db_schema import init_tracked_stocks_table, upsert_stock

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger(__name__)

def fetch_raw_aggregated_portfolio():
    api_key = os.environ.get('ETORO_API_KEY')
    user_key = os.environ.get('ETORO_USER_KEY')
    
    if not api_key or not user_key:
        log.error("ETORO API Keys are not set in environment")
        raise EnvironmentError("Missing API credentials")
    
    headers = {
        "x-api-key": api_key,
        "x-user-key": user_key,
        "x-request-id": str(uuid.uuid4()),
        "Accept": "application/json",
    }

    log.info(f"Calling {AGGREGATE_PORTFOLIO_ENDPOINT}")
    res = requests.get(AGGREGATE_PORTFOLIO_ENDPOINT, headers=headers, timeout=30)
    res.raise_for_status()
    log.info(f"Status code: {res.status_code}")

    return res.json()

def load_instrument_mapping(path=INSTRUMENT_MAPPING_PATH):
    """
    Get the cached fetch_instruments.py
    """
    with open(path, "r") as f:
        mapping = json.load(f)
    
    log.info(f"Loaded {len(mapping)} instrument mapping from {path}")
    return mapping

def sync_portfolio_to_tracked_stocks(data, instrument_mapping):
    count, unresolved = 0,0

    for agg in data.get("instrumentsAggregates", []):
        inst_id = str(agg["instrumentId"])
        ticker = instrument_mapping.get(inst_id)

        if ticker is None:
            unresolved += 1
            log.warning(f"No ticker mapping for instrumentId = {inst_id} -- skipping")
            continue

        upsert_stock(
            DB_PATH,
            ticker=ticker,
            status="portfolio",
            entry_price=round(agg["netAvgOpenRate"], 4),
            source="etoro"
        )
        count += 1

    totals = data.get("accountTotals", {})
    log.info(f"POrtfolio sync complete: {count} holding upserted, {unresolved} unresolved."
             f"Account total value: {totals.get('accountTotalValue')}, "
             f"P&L: {totals.get('accountCurrentPnl')}")

def main():
    init_tracked_stocks_table(DB_PATH)
    data = fetch_raw_aggregated_portfolio()
    mapping = load_instrument_mapping()
    sync_portfolio_to_tracked_stocks(data, mapping)

if __name__ == "__main__":
    main()