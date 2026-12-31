@echo off
chcp 65001 >nul
setlocal EnableExtensions
cd /d "%~dp0"
echo ============================================================
echo   WC3 Inv18 v8.49 - GO BAN THU NGHIEM "early hook" ^(x86\ClientSdk.dll^)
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
if exist "%X86DIR%\ClientSdk_orig.dll" (
  move /y "%X86DIR%\ClientSdk_orig.dll" "%X86DIR%\ClientSdk.dll" >nul
  if errorlevel 1 (echo [LOI] Khong tra lai duoc x86\ClientSdk.dll goc) else (echo [OK] Da tra lai x86\ClientSdk.dll goc cua game)
) else (
  echo [LUU Y] Khong thay x86\ClientSdk_orig.dll - co the chua tung cai, giu nguyen ClientSdk.dll.
)
reg delete "HKCU\Environment" /F /V WC3INV18_EARLY_HOOK >nul 2>&1
echo [OK] Da xoa bien moi truong WC3INV18_EARLY_HOOK ^(cho tien trinh moi^).
if exist "%ROOT%\wc3_inv18\earlyhook_on.txt" del /f /q "%ROOT%\wc3_inv18\earlyhook_on.txt"
echo.
echo   Da tro ve nhu v8.48: khong con phan thu nghiem. Mod chinh ^(chon toi da 12^) van hoat dong binh thuong.
echo   Bat lai: chay install_earlyhook_inv18.bat.
pause
exit /b 0
