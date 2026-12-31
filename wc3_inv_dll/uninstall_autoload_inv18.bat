@echo off
chcp 65001 >nul
setlocal EnableExtensions
cd /d "%~dp0"
echo ============================================================
echo   WC3 INV14 v8.46 - GO TUY CHON TU DONG NAP MOD (x86\version.dll)
echo ============================================================
echo.
set "ROOT="
if exist "%CD%\x86\Warcraft III.exe" set "ROOT=%CD%"
if not defined ROOT if exist "%CD%\Warcraft III.exe" for %%I in ("%CD%\..") do set "ROOT=%%~fI"
if not defined ROOT (
  echo [LOI] Hay dat file nay trong thu muc goc Warcraft III ^(co thu muc con x86\ chua "Warcraft III.exe"^) roi chay lai.
  pause
  exit /b 1
)
set "X86DIR=%ROOT%\x86"
tasklist /fi "imagename eq Warcraft III.exe" 2>nul | find /i "Warcraft III.exe" >nul && (
  echo [LOI] Warcraft III dang chay. Hay thoat game roi chay lai.
  pause
  exit /b 1
)

if not exist "%X86DIR%\version.dll" (
  echo [OK] Khong co x86\version.dll - khong can go.
) else if exist "%ROOT%\wc3_inv18\autoload_on.txt" (
  del /f /q "%X86DIR%\version.dll"
  if exist "%X86DIR%\version.dll" (echo [LOI] Khong xoa duoc x86\version.dll) else (echo [OK] Da xoa x86\version.dll cua mod)
) else (
  echo [LUU Y] x86\version.dll khong phai do install_autoload_inv18.bat cai - giu nguyen.
)
if not exist "%X86DIR%\version.dll" if exist "%X86DIR%\version_backup_truoc_inv18.dll" (
  move /y "%X86DIR%\version_backup_truoc_inv18.dll" "%X86DIR%\version.dll" >nul && echo [OK] Da tra lai x86\version.dll truoc khi cai
)
if exist "%ROOT%\wc3_inv18\autoload_on.txt" del /f /q "%ROOT%\wc3_inv18\autoload_on.txt"
echo.
echo   Mod van con nhung KHONG tu nap nua ^(v8.29 khong con launcher / attach^). Bat lai: chay install_inv18.bat.
pause
exit /b 0
