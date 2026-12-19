@echo off
REM Build WC3_RPG_Analyzer.exe tren Windows (can Python 3.11/3.12 64-bit trong PATH)
REM GUI PySide6 - ghim 6.8.3: Qt >= 6.9 can icuuc.dll cua Windows 10 1903+ (khong co tren Wine / Windows cu)
chcp 65001 >nul
cd /d "%~dp0"
python -m pip install --upgrade pyinstaller mpyq "PySide6-Essentials==6.8.3" "Pillow==11.3.0" || goto :err
python -m PyInstaller --clean --noconfirm --distpath exe_out --workpath exe_work WC3_RPG_Analyzer.spec || goto :err
echo.
echo Xong: exe_out\WC3_RPG_Analyzer.exe
pause
exit /b 0
:err
echo LOI khi build.
pause
exit /b 1
