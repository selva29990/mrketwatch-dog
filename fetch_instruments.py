"""
The etoro api gives data in InstrumentId, this class helps us to get the ticker using instrument id
This uses API to get the latesty data then cache it locally
"""

import os 
import json
import uuid
import logging
import requests
from datetime import datetime, timezone

from config import INSTRUMENTS_ENDPOINT, INSTRUMENT_MAPPING_PATH

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger(__name__)

def fetch_raw_trading_data():
    #calls the eToro endpoint to get the raw response of portfolio
    api_key = os.environ.get("ETORO_API_KEY")
    user_key = os.environ.get("ETORO_USER_KEY")

    if not api_key or not user_key:
        log.error("ETORO API keys are not set in environment")
        raise EnvironmentError("MIssing API Credentials")
    
    headers = {
        "x-api-key": api_key,
        "x-user-key": user_key,
        "x-request-id": str(uuid.uuid4()),
        "Accept": "application/json",
    }

    log.info(f"calling {INSTRUMENTS_ENDPOINT}")
    response = requests.get(INSTRUMENTS_ENDPOINT, headers=headers, timeout=30)
    response.raise_for_status()
    #log.info(f"Printing Response in JSON: {response.json()}")
    log.info(f"Status code: {response.status_code}")
    log.info(f"Response length (chars): {len(response.text)}")
    log.info(f"Response headers: {dict(response.headers)}")

    with open("raw_response_debug.json", "w", encoding="utf-8") as f:
        f.write(response.text)

    return response.json()

def build_mapping_instruments_to_ticker(raw_trading_data):
    #converting API reponse with instrument id to ticker 
    mapping = {}
    items = raw_trading_data.get("instrumentDisplayDatas", [])

    if not items:
        log.warning(f"No instrumentDisplayDatas found. top- level keys were: {list(raw_trading_data.keys())}")

    for item in items:
        if not isinstance(item, dict):
            log.warning(f"Skipping non-dict instrument entry: {item}")
            continue

        inst_id = str(item.get("instrumentID") or item.get("instrumentId") or item.get("id"))
        ticker = item.get("symbolFull") or item.get("ticker") or item.get("symbol")
        if inst_id and ticker:
            mapping[inst_id] = ticker
        else:
            log.warning(f"Skipping malformed instrument entry: {item}")
    
    log.info(f"Build mapping for {len(mapping)} instruments")
    return mapping

def save_cache(mapping, path=INSTRUMENT_MAPPING_PATH):
    with open(path, "w") as f:
        json.dump(mapping, f, indent=2)
    log.info(f"Saved mapping to {path} at {datetime.now(timezone.utc).isoformat()}")

if __name__ == "__main__":
    raw = fetch_raw_trading_data()

    with open("raw_instruments_debug.json", "w") as f:
        json.dump(raw, f, indent=2)

    mapping = build_mapping_instruments_to_ticker(raw)
    save_cache(mapping)
    print(f"\nDone. {len(mapping)} instruments mapped and cached to {INSTRUMENT_MAPPING_PATH}")
