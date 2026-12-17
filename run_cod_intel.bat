@echo off
cd /d "%~dp0"
py cod_intel.py
if errorlevel 1 pause
