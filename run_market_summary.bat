@echo off
REM run_market_summary.bat
REM Purpose: activates venv and runs market_summary.py with whatever
REM region codes are passed in as arguments.
REM Called by Task Scheduler, once per region-batch, e.g.:
REM   run_market_summary.bat KR CN
REM   run_market_summary.bat SG IN AE

cd /d C:\Selva\Projects\market-watchdog-local
call venv\Scripts\activate.bat
python market_summary.py %* >> run_log.txt 2>&1