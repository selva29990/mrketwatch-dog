# market-watchdog

A local, zero-cost AI pipeline that watches my stock portfolio and watchlist, scores incoming news for real investment impact using a locally-run LLM, and pushes only the alerts that matter to my phone — built end-to-end as a hands-on **CPMAI (CRISP-DM for AI)** case study.

> Built by [Selvabalaji Ethiraji](https://linkedin.com/in/selvabalajie) — Lead Software Engineer transitioning into AI Project Development/Management. This project doubles as a working personal tool and a demonstrable AI project lifecycle: business framing → data prep → model development (prompt engineering, not fine-tuning) → evaluation → operationalization.

---

## The problem

Actively investing means watching for the moments that matter — earnings beats, M&A rumors, analyst upgrades, guidance changes — especially around high-volatility windows like quarterly results. But financial news feeds are noisy: dozens of low-signal items (routine "top movers" roundups, repeated analyst mentions) bury the few that actually move a thesis. Manually monitoring ~170+ tracked tickers isn't sustainable.

**Goal:** get alerted only on genuinely high-impact news for stocks I actually hold or watch — within an hour or two of it breaking — without paying for a SaaS product or a cloud LLM subscription.

---

## What it does

- Tracks ~170 tickers across a personal Holdings / Watchlist / Avoid list (maintained in Excel, my own conviction notes and scores)
- Pulls live portfolio positions from the eToro API and fresh news from Finnhub every run
- Scores each news item's impact (`HIGH` / `MEDIUM_HIGH` / `MEDIUM` / `LOW`) using a **locally-run LLM** (Llama 3.2 3B via Ollama), grounded in my own portfolio notes via few-shot prompting
- Flags earnings-day tickers automatically via a daily earnings calendar check
- Sends only `HIGH` / `MEDIUM_HIGH` alerts to my phone (Pushover), with a direct link to the article
- Logs every decision — alerted or suppressed — to a local SQLite database with full traceability (run IDs, per-item tracking IDs)
- Runs unattended on a schedule (Windows Task Scheduler), fully local, $0 recurring cost
- A local web dashboard for on-demand ticker lookups, alert history, and log inspection
- A separate daily "market close" digest, summarizing macro news across 7 global markets (USA, EU, South Korea, India, China, Singapore, UAE)

---
 
## Screenshots
 
| Web Dashboard | Mobile Alert |
|---|---|
| ![Dashboard](demo/Dashboard-Overview.png) | ![Pushover Alert](demo/Pushover.jpeg) |
 
---
## Architecture

```mermaid
flowchart TB
    subgraph Sources["Data Sources (free tier)"]
        A1["eToro API — live positions"]
        A2["Excel — Score/Why/Avoid notes"]
        A3["Finnhub — news + earnings calendar"]
        A4["Google News RSS — regional market news"]
    end

    subgraph Ingestion["Scheduled Pipeline (pipeline.py)"]
        B1["excel_reader.py"]
        B2["news_fetcher.py"]
        B3["fetch_instruments.py + aggregate_positions.py"]
    end

    subgraph Model["Local LLM Scoring"]
        C1["ai_scorer.py + prompts_examples.py"]
        C2["Ollama — Llama 3.2 3B"]
    end

    subgraph Storage["SQLite (db_logger.py)"]
        D1[("pipeline_runs")]
        D2[("log_events")]
        D3[("alert_decision")]
        D4[("seen_items — dedup")]
    end

    subgraph Output["Delivery"]
        E1["alert_dispatcher.py → Pushover"]
        E2["web_app.py — local dashboard"]
        E3["market_summary.py — daily regional digest"]
    end

    A1 --> B3
    A2 --> B1
    A3 --> B2
    B1 --> C1
    B2 --> C1
    B3 --> B1
    C1 --> C2
    C2 --> C1
    C1 --> D2
    C1 --> D3
    D4 -.dedup check.-> C1
    D3 --> E1
    D1 & D2 & D3 --> E2
    A4 --> E3
    E3 --> C2
```

**Design principle:** the LLM never answers from memory. Every fact it scores against (news content, my conviction notes, today's date) is fetched fresh and injected into the prompt each run — this is a deliberate retrieval-grounded design, not just prompt engineering for its own sake.

---

## CPMAI lifecycle mapping

| Phase | What was done |
|---|---|
| **1. Business Understanding** | Defined the pain point (news noise vs. signal), success criteria (alert within 1-2 hrs, low false-positive rate), and scope (portfolio + watchlist, not the whole market) |
| **2. Data Understanding & Preparation** | Evaluated eToro's PDF export (found unusable — closed positions only) vs. the eToro Public API (found, adopted); mapped Excel conviction data as the labeling/context layer |
| **3. Model Development** | Chose few-shot prompting over fine-tuning for a fast, low-cost MVP; iteratively calibrated the `MEDIUM_HIGH` threshold after reviewing real false negatives (see below) |
| **4. Model Evaluation** | Built `view_logs.py` / `check_today.py` to audit false positive/negative rates against real alert history; adjusted prompt definitions based on findings |
| **5. Operationalization** | Scheduled, unattended execution; structured SQLite audit trail; phone delivery; local dashboard; documented and resolved real production issues (below) |

---

## Real engineering problems solved

A few worth calling out — this is where most of the actual learning happened:

- **Silent data-loss bug in dedup design:** initial dedup logic checked the wrong variable, meaning earnings-day alerts could never be deduplicated. Caught via log auditing, not by assumption.
- **API field-name typos causing silent 0-result failures:** `instrumentDisplaysDatas` vs. the API's actual `instrumentDisplayDatas` — a single extra letter caused the instrument-ID-to-ticker mapping to silently return empty for days, masked by no exception being thrown.
- **Non-obvious sleep/wake root cause:** intermittent multi-hour pipeline gaps were eventually traced not to Wake Timer settings (the obvious first suspect) but to Windows' **separate "on battery" sleep timeout**, which persisted even after "plugged in" was fixed — found by directly correlating log timestamp gaps against power settings.
- **Prompt calibration from real misses:** an analyst-upgrade-with-price-target news item was being under-classified as `MEDIUM` instead of `MEDIUM_HIGH`; fixed by tightening the few-shot examples and system prompt definitions based on the specific real-world miss, not synthetic test cases.
- **Windows file-mode encoding bug:** a debug file write using `open(path, "w")` without explicit UTF-8 encoding silently corrupted non-ASCII characters — a common but easy-to-miss cross-platform gotcha.

---

## Tech stack

| Layer | Choice | Why |
|---|---|---|
| LLM inference | Ollama + Llama 3.2 3B | Free, local, fast enough for classification-style tasks; no per-request cost |
| Language | Python | Fast iteration, rich ecosystem for both data + web |
| Storage | SQLite | Zero-setup, file-based, sufficient for single-user scale with full audit trail |
| Web dashboard | Flask | Minimal, reuses pipeline modules directly, no separate API layer needed |
| Portfolio data | eToro Public API | Live holdings, free for account holders |
| News | Finnhub (free tier) | Company news + earnings calendar in one provider |
| Regional market news | Google News RSS | No API key, free, genuine per-country coverage that Finnhub's free tier lacks |
| Notifications | Pushover | Purpose-built for alerting (priority levels), cheap one-time cost |
| Scheduling | Windows Task Scheduler | No infrastructure needed for a single-machine MVP |
| Secrets | python-dotenv (`.env`) | Portable across manual runs, batch scripts, and scheduled tasks |

---

## Project structure

```
market-watchdog-local/
├── config.py                  # shared constants (paths, URLs, model name)
├── db_logger.py                # SQLite structured logging + audit trail
├── excel_reader.py             # reads Holdings/Watchlist/Avoid tabs
├── fetch_instruments.py        # eToro instrumentID → ticker mapping
├── aggregate_positions.py      # collapses raw positions into net holdings
├── news_fetcher.py             # Finnhub news + earnings calendar
├── prompts_examples.py         # LLM system prompt + few-shot examples
├── ai_scorer.py                # calls Ollama, parses impact classification
├── alert_dispatcher.py         # Pushover push notifications
├── pipeline.py                 # main orchestration loop
├── market_summary.py           # daily regional market-close digest
├── web_app.py                  # local Flask dashboard
├── view_logs.py / check_today.py  # log inspection utilities
├── run_pipeline.bat / run_market_summary.bat  # Task Scheduler wrappers
├── requirements.txt
└── .env                        # API keys (gitignored, never committed)
```

---

## Setup

```bash
git clone <this-repo>
cd market-watchdog-local
python -m venv venv
venv\Scripts\activate          # Windows
pip install -r requirements.txt
```

Create a `.env` file (never committed) with:
```
ETORO_API_KEY=...
ETORO_USER_KEY=...
FINNHUB_API_KEY=...
PUSHOVER_API_TOKEN=...
PUSHOVER_USER_KEY=...
```

Install [Ollama](https://ollama.com) and pull the model:
```bash
ollama pull llama3.2:3b
```

Run once manually:
```bash
python pipeline.py
```

Or schedule it (Windows Task Scheduler, `run_pipeline.bat`, repeat every ~25 min).

---

## Roadmap

- [ ] MCP-based agent orchestration — model dynamically selects which data source to query, rather than a hardcoded fetch sequence
- [ ] Persistent master ticker table (survive Excel edits without losing history)
- [ ] Conversational Q&A over portfolio/alert history, grounded in the same local LLM
- [ ] Scoped on-demand runs (Portfolio-only / Watchlist-only / Avoid-recheck)
- [ ] Quarterly results tracking (reported EPS/revenue vs. estimates)

---

## License

Personal project, shared for portfolio purposes. Not intended for redistribution as a packaged product.

Used Claude to generate this. 