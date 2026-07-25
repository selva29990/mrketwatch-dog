"""
One time change to move the data load from excel to the sqlite, to main one source of truth and track the changes.
"""

import logging
import openpyxl

from config import DB_PATH, EXCEL_PORTFOLIO_PATH
from db_schema import init_tracked_stocks_table, upsert_stock

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger(__name__)

HOLDINGS_MAP = {
    "score": "Score",
    "entry_price": "Current $",
    "next_earnings": "Next Earnings Date",
    "why": "Evidence/Why",
}
WATCHLIST_MAP = {
    "score": "Score",
    "entry_price": "Entry price",
    "catalyst": "Catalyst",
    "why": "Why",
}
AVOID_MAP = {
    "why": "Why",  # off-thesis / skip reason column
}
 
TAB_CONFIG = [
    ("Watchlist", "watchlist", WATCHLIST_MAP),
    ("Avoid_ReviewLater", "avoid", AVOID_MAP),
    ("Holdings", "portfolio", HOLDINGS_MAP),
]

def find_header_row(ws, max_scan_rows=5):
    for row_num in range(1, max_scan_rows + 1):
        header_row = [cell.value for cell in ws[row_num]]
        col_index  = {name: idx for idx, name in enumerate(header_row) if name is not None}
        if "Ticker" in col_index:
            return row_num, col_index
    return None, None
        
def migrate_tab(ws, status, field_map):
    """
    read the excel tabs and upsert each row into tracked_Status.
    """

    header_row, col_index = find_header_row(ws)

    if col_index is None:
        first_row = [cell.value for cell in ws[1]]
        log.error(f"No 'Ticker' column found in first 5 rows -- skipping. Row 1 was: {first_row}")
        return 0 
    
    count = 0
    for row in ws.iter_rows(min_row=header_row + 1, values_only=True):
        ticker = row[col_index["Ticker"]]
        if ticker is None:
            continue
        if str(ticker).strip().upper() == "TOTAL":
            break

        fields = {}
        for db_field, excel_header in field_map.items():
            if excel_header in col_index:
                val = row[col_index[excel_header]]
                if val is not None:
                    fields[db_field] = val
        
        upsert_stock(DB_PATH, ticker=str(ticker).strip(), status=status, source="excel_migration", **fields)

        count += 1
    return count

def main():
    init_tracked_stocks_table(DB_PATH)
    wb = openpyxl.load_workbook(EXCEL_PORTFOLIO_PATH, data_only=True)

    total = 0
    for tab_name, status, field_map in TAB_CONFIG:
       if tab_name not in wb.sheetnames:
           log.warning(f"Tab '{tab_name}' not found in workbook -- skipping")
           continue
       ws = wb[tab_name]
       n = migrate_tab(ws, status, field_map) 
       log.info(f"Migrated {n} rows from '{tab_name}' as status='{status}'")
       total += n
    log.info(f"Migration Complete: {total} total rows into trac ked_stocks")

if __name__ == "__main__":
    main()
