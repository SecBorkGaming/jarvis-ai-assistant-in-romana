@echo off
cd /d "%~dp0"
title Jarvis 0.1 Beta
if not exist "jarvis_thoughts.txt" echo === Jarvis 0.1 Beta - Live Logs ===> jarvis_thoughts.txt
start "Jarvis - Live Logs" powershell -NoExit -Command "Get-Content '.\jarvis_thoughts.txt' -Wait -Tail 25"
.\jarvis-env\Scripts\python.exe jarvis.py
pause
