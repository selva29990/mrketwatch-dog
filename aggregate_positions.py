"""
Why - The Etoro returns one row per indovidual buy not the one row per net 
holding. This is to collapse all rows sharing the same instrument id into single net 
position. 
"""

import json
import logging

from config import INSTRUMENT_MAPPING_PATH

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger(__name__)

def load_instrument_mapping(path=INSTRUMENT_MAPPING_PATH):
    """Loads the cached instrumentID"""
    try:
        with open(path, "r") as f:
            mapping = json.load(f)
        log.info(f"Loaded {len(mapping)} instrument mapping from {path}")
        return mapping
    except FileNotFoundError:
        log.error(f"{path} not found. Run fetch_instruments.py first to create the cache file")
        raise

def aggregate_positions(positions, instrument_mapping):
    """
    aggregate the position from cache
    returns : dict {
    "AAPL": {
            "instrumentID": 1012,
            "total_units": 1.24,
            "weighed_avg_open_rate": 3443.45,
            "num_buys": 12,
            "latest_open_date": "<datetime>"
            }
        }
    """
    grouped = {}

    for pos in positions:
        inst_id = str(pos["instrumentID"])
        ticker = instrument_mapping.get(inst_id)

        if ticker is None:
            log.warning(f"No ticker mapping found for instrumentID= {inst_id}. Skipping this position.")
            continue

        units = pos.get("units", 0)
        open_rate = pos.get("openRate", 0)
        open_date = pos.get("openDateTime", "")

        if ticker not in grouped:
            grouped[ticker] = {
                "instrumentID": inst_id,
                "total_units": 0.0,
                "_weighted_sum": 0.0,
                "num_buys": 0,
                "latest_open_date": open_date,
            }
        
        g = grouped[ticker]
        g["total_units"] += units
        g["_weighted_sum"] += units * open_rate
        g["num_buys"] += 1
        if open_date > g["latest_open_date"]:
            g["latest_open_date"] = open_date
        
    for ticker, g in grouped.items():
        g["weighted_avg_open_rate"] = (
            g["_weighted_sum"] / g["total_units"] if g["total_units"] else 0
        )
        del g["_weighted_sum"]
    
    log.info(f"Aggregated {len(positions)} raw positions rows into {len(grouped)} net holdings")
    return grouped

if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage: python aggregate_positions.py <path_to_positions_json>")
        print("(save your eToro API 'clientPOrtfolio' response to a .json file first)")
        sys.exit(1)
    
    with open(sys.argv[1]) as f:
        data = json.load(f)
    

    positions = data["clientPortfolio"]["positions"]
    mapping = load_instrument_mapping()
    holding = aggregate_positions(positions, mapping)

    print(json.dumps(holding, indent=2))