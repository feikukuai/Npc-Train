@echo off
setlocal EnableExtensions
title NPC QA - Build Inputs
rem ======================================================================
rem   Step 1/3: build the player-utterance input list.
rem   Output: expertnet\zh\qa_inputs.jsonl
rem
rem   - Reads npc_profile.json -> io.inputs (same path is written).
rem   - Merges existing annotation files and, with --full, also turns the
rem     compound-sentence table into question form.
rem   - To raise/lower coverage, change MAXCH below (12 = <=12 chars).
rem ======================================================================

cd /d "%~dp0"
set "MAXCH=12"
set "LIMIT=10000000"

where py >nul 2>nul
if errorlevel 1 (
  echo [ERROR] Python launcher "py" not found. Install Python 3 first.
  pause
  exit /b 1
)

echo =================  STEP 1/3  BUILD INPUTS  =================
echo Source files : qa_full / qa_pairs / intent_qa (+ compound table)
echo Max chars    : %MAXCH%
echo Sample limit : %LIMIT%
echo Output       : expertnet\zh\qa_inputs.jsonl
echo ============================================================
echo.

py "%~dp0tools\build_qa_inputs.py" --full --max-chars %MAXCH% --limit %LIMIT%

echo.
echo Done. Next: double-click npc_qa_pipeline.bat
pause
