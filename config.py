from pathlib import Path
from dotenv import load_dotenv

load_dotenv()
PROJECT_ROOT = Path(__file__).parent

API_BASE_URL = "https://public-api.etoro.com/api/v1"
INSTRUMENTS_ENDPOINT = f"{API_BASE_URL}/market-data/instruments"
WATCHLISTS_ENDPOINT = f"{API_BASE_URL}/watchlists"
AGGREGATE_PORTFOLIO_ENDPOINT = f"{API_BASE_URL}/trading/info/aggregate-portfolio"
SP500_CSV_URL = "https://raw.githubusercontent.com/datasets/s-and-p-500-companies/master/data/constituents.csv"
SP500_CACHE_PATH = PROJECT_ROOT / "sp500_constituents.json"
SP500_REFRESH_DAYS = 7  # WHY 7: constituents change maybe a few times a year -- weekly is plenty fresh

INSTRUMENT_MAPPING_PATH = PROJECT_ROOT / "instrument_mapping.json"
DB_PATH = PROJECT_ROOT / "market_watchdog.db"

OLLAMA_MODEL = "llama3.2:3b"
OLLAMA_HOST = "http://localhost:11434"

EXCEL_PORTFOLIO_PATH = PROJECT_ROOT /"Selva_Portfolio.xlsx"

POLL_INTERVAL_MINUTES = 5  # in seconds

FINHUB_BASE_URL = "https://finnhub.io/api/v1"
NEWS_LOCKBACK_DAYS = 1

PUSHOVER_API_URL = "https://api.pushover.net/1/messages.json"
