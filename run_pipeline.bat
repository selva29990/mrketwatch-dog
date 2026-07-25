@echo off
REM run_pipeline.bat
REM Purpose: activates the project venv and runs pipeline.py
REM called by windows task scheduler on recurring interval.
REM Console output is appended to run_log (batch log) for quick debugging
REM seperate from structured SQLite logs.

cd /d C:\Selva\Projects\market-watchdog-local
call venv\Scripts\activate.bat
python pipeline.py >> run_log.txt 2>&1