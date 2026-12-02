@echo off
title Care Companion - Down Syndrome Support Agent (Port 8001)
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" start_support_agent.py %*
) else (
    python start_support_agent.py %*
)
if errorlevel 1 pause
