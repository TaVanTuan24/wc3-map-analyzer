@echo off
chcp 65001 >nul
setlocal EnableExtensions
cd /d "%~dp0"
echo ============================================================
echo   WC3 INV14 v8.38 - TUY CHON: TU DONG NAP MOD KHI MO GAME (x86\version.dll)
echo   Mod duoc nap ngay khi mo Warcraft III.exe, ngu yen o Main Menu / Custom Game
echo   ^(khong hook, khong quet bo nho^), kich hoat ngay khi tran bat dau.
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

if not exist "%ROOT%\wc3_inv18\wc3_inv18.dll" (
  echo [LOI] Chua cai mod. Hay chay install_inv18.bat truoc.
  pause
  exit /b 1
)
set "SRC_V=%~dp0wc3_inv18\autoload\version.dll"
if not exist "%SRC_V%" set "SRC_V=%ROOT%\wc3_inv18\autoload\version.dll"
if not exist "%SRC_V%" (
  echo [LOI] Thieu file wc3_inv18\autoload\version.dll trong goi.
  pause
  exit /b 1
)
if exist "%X86DIR%\version.dll" if not exist "%ROOT%\wc3_inv18\autoload_on.txt" (
  if not exist "%X86DIR%\version_backup_truoc_inv18.dll" (
    copy /y "%X86DIR%\version.dll" "%X86DIR%\version_backup_truoc_inv18.dll" >nul
    echo [OK] Da sao luu x86\version.dll dang co -^> x86\version_backup_truoc_inv18.dll
  )
)
rem --- v8.32: kiem tra ket qua chep (file dang bi game khoa / khong co quyen ghi -> bao loi, khong ghi autoload_on.txt) ---
set "V_FAIL="
copy /y "%SRC_V%" "%X86DIR%\version.dll" >nul
if errorlevel 1 set "V_FAIL=1"
if not exist "%X86DIR%\version.dll" set "V_FAIL=1"
if defined V_FAIL (
  echo [LOI] Khong chep duoc x86\version.dll. Hay thoat Warcraft III neu dang mo. Neu Windows Defender chan, hay cho phep file trong Protection history roi chay lai.
  pause
  exit /b 1
)
> "%ROOT%\wc3_inv18\autoload_on.txt" echo x86\version.dll do install_autoload_inv18.bat cai ^(WC3 Inv18 v8.38^). Go bang uninstall_autoload_inv18.bat.
if exist "%ROOT%\wc3_inv18\proxy_off.txt" del /f /q "%ROOT%\wc3_inv18\proxy_off.txt"
echo [OK] Da cai x86\version.dll ^(tu dong nap mod^).
echo.
echo   Mo game bang shortcut / Warcraft III.exe nhu binh thuong. KHONG can launcher.
echo   Log: wc3_inv18\wc3_inv18_proxy.log va x86\wc3_inv18.log
echo   Tam tat khong can go: tao file wc3_inv18\proxy_off.txt
echo   Neu Custom Game mat danh sach map hoac game loi: chay uninstall_autoload_inv18.bat
echo   ^(hoac tao file wc3_inv18\proxy_marker_mode.txt de chi nap mod khi tran bat dau^).
pause
exit /b 0
