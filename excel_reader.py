"""
WHAT : Reads my portfolio and watchlist tickers into simple structure, the score the 
news impact using LLM - open source
"""

import logging
import openpyxl

from config import EXCEL_PORTFOLIO_PATH

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger(__name__)

def _read_sheet_rows(sheet):
    """
    Finds the header rows andn build a coliumn name, then index map from it. then 
    creates one dict per data row
    """
    header_row_idx = None
    header=[]

    for row in sheet.iter_rows(min_row=1, max_row=10):
        first_cell = row[0].value
        if first_cell == "Ticker":
            header_row_idx = row[0].row
            headers = [cell.value for cell in row]
            break

    if header_row_idx is None:
        log.warning(f"No header row found in '{sheet.title}'")
        return
    
    for row in sheet.iter_rows(min_row=header_row_idx + 1):
        ticker = row[0].value
        if ticker is None or str(ticker).strip().upper() in ("", "TOTAL"):
            break
        record = {}
        for col_idx, header in enumerate(headers):
            if header is None:
                continue
            record[header]=row[col_idx].value if col_idx < len(row) else None
        yield record

def load_portfolio(path=EXCEL_PORTFOLIO_PATH):
    """
    Returns --> holding, watchlist, avoid_reviewlater 
    """
    log.info(f"Loading portfolio excel from {path}")
    wb = openpyxl.load_workbook(path, data_only=True)

    result = {"holdings": {}, "watchlist": {}, "avoid": {}}
    sheet_map = {
        "Holdings": "holdings",
        "Watchlist": "watchlist",
        "Avoid_ReviewLater": "avoid"
    }

    for sheet_name, key in sheet_map.items():
        if sheet_name not in wb.sheetnames:
            log.warning(f"sheet '{sheet_name}' not found in workbook")
            continue
        sheet = wb[sheet_name]
        count = 0
        for record in _read_sheet_rows(sheet):
            ticker = str(record["Ticker"]).strip().upper()
            result[key][ticker] = record
            count += 1
        log.info(f"Loaded {count} rows from '{sheet_name}'")
    return result

def get_ticker_context(portfolio, ticker):
    """
    Looks up a single ticker across all 3 tabs. Returns a dict with
    whatever's relevant for building the LLM prompt, or None if the
    ticker isn't tracked at all.
    """
    ticker = ticker.upper()

    if ticker in portfolio["avoid"]:
        row = portfolio["avoid"][ticker]
        return {
            "ticker": ticker,
            "status": "AVOID",
            "score": None,
            "why": row.get("Reason Parked"),
        }

    if ticker in portfolio["holdings"]:
        row = portfolio["holdings"][ticker]
        return {
            "ticker": ticker,
            "status": "HOLDING",
            "score": row.get("Score"),
            "next_result": row.get("Next Result"),
            "why": row.get("Why") or row.get("Combined Highlights"),
        }

    if ticker in portfolio["watchlist"]:
        row = portfolio["watchlist"][ticker]
        return {
            "ticker": ticker,
            "status": "WATCHLIST",
            "score": row.get("Score"),
            "trigger": row.get("Trigger"),
            "why": row.get("Why"),
        }

    return None

if __name__ == "__main__":
    portfolio = load_portfolio()
    print(f"\nHoldings: {len(portfolio['holdings'])}")
    print(f"Watchlist: {len(portfolio['watchlist'])}")
    print(f"Avoid: {len(portfolio['avoid'])}")

    sample_ticker = next(iter(portfolio["holdings"]), None)
    if sample_ticker:
        print(f"\nSample look up for {sample_ticker}")
        print(get_ticker_context(portfolio, sample_ticker))