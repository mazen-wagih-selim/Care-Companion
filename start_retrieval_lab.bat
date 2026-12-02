@echo off
title Retrieval Lab - Down Syndrome RAG Engine (Port 8000)
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" start_retrieval_lab.py %*
) else (
    python start_retrieval_lab.py %*
)
if errorlevel 1 pause
