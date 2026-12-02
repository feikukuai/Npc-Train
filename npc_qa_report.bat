@echo off
setlocal EnableExtensions
title NPC QA - Report
rem ======================================================================
rem   Step 3/3: summarize the generated QA table.
rem   Reads io.output from npc_profile.json, prints success rate / length /
rem   duplicates / samples, and writes qa_report.csv next to this file.
rem ======================================================================

cd /d "%~dp0"

where py >nul 2>nul
if errorlevel 1 (
  echo [ERROR] Python launcher "py" not found. Install Python 3 first.
  pause
  exit /b 1
)

echo =================  STEP 3/3  REPORT  =================
py "%~dp0tools\qa_report.py" --profile "%~dp0npc_profile.json" --csv "%~dp0qa_report.csv"
echo.
echo CSV: qa_report.csv
pause
