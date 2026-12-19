@echo off
chcp 65001 >nul
if "%~1"=="" (
  echo Keo tha file map .w3x/.w3m len file nay, hoac: run_cli.bat map.w3x
  pause
  exit /b 1
)
python wc3_extract.py %*
pause
