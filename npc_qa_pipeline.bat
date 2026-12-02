@echo off
setlocal EnableExtensions
title NPC QA Pipeline
rem ======================================================================
rem   NPC single-turn QA pipeline  --  double-click to start / resume
rem ======================================================================
rem   WHAT IT DOES
rem     Reads npc_profile.json (persona / answer length / API / batch),
rem     reads the input list (io.inputs), asks the LLM in batches,
rem     and appends "input -> answer" rows to io.output.
rem
rem   SAFE TO RE-RUN
rem     Finished inputs are skipped automatically. Close this window or
rem     create STOP.flag next to this .bat to stop after the current batch.
rem
rem   SWITCH NPC
rem     Edit npc_profile.json: name / persona / max_chars / inputs.
rem     No code change. Output file can be changed too.
rem
 rem   API
rem     Set the key environment variable named in api.key_env, e.g.
rem         set AMD_KEY=rc-...
rem     Rate limit is api.rpm (requests per minute).
rem ======================================================================

cd /d "%~dp0"

where py >nul 2>nul
if errorlevel 1 (
  echo [ERROR] Python launcher "py" not found. Install Python 3 first.
  pause
  exit /b 1
)

if "%AMD_KEY%"=="" (
  echo [INFO] AMD_KEY is not set in this window.
  echo        Set it first, for example:
  echo            set AMD_KEY=rc-xxxxxxxx
  echo.
)

echo =====================  NPC QA PIPELINE  =====================
echo Profile : npc_profile.json
echo Output  : see io.output inside the profile
echo Stop    : close this window, or create STOP.flag here
echo =============================================================
echo.

py "%~dp0tools\npc_qa_pipeline.py" --profile "%~dp0npc_profile.json"

echo.
echo Pipeline exited. Re-run this .bat to resume.
pause
