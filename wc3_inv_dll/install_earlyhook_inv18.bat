@echo off
chcp 65001 >nul
setlocal EnableExtensions
cd /d "%~dp0"
echo ============================================================
echo   WC3 Inv18 v8.49 - CAI THU NGHIEM "Chon 24 unit tren Windows that"
echo   (early hook: proxy ClientSdk.dll + bien moi truong WC3INV18_EARLY_HOOK=1)
echo   Mac dinh game KHONG chay phan thu nghiem; chi bat sau khi chay file nay.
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
  echo [LOI] Chua cai mod. Hay chay install_inv18.bat ^(va install_autoload_inv18.bat^) truoc.
  pause
  exit /b 1
)
set "SRC_C=%~dp0wc3_inv18\earlyhook\ClientSdk.dll"
if not exist "%SRC_C%" set "SRC_C=%ROOT%\wc3_inv18\earlyhook\ClientSdk.dll"
if not exist "%SRC_C%" (
  echo [LOI] Thieu file wc3_inv18\earlyhook\ClientSdk.dll trong goi.
  pause
  exit /b 1
)
if not exist "%X86DIR%\ClientSdk.dll" (
  echo [LOI] Khong thay x86\ClientSdk.dll goc cua game. Dung sai thu muc?
  pause
  exit /b 1
)
rem --- sao luu ClientSdk.dll GOC -> ClientSdk_orig.dll (proxy se chuyen tiep sang file nay) ---
rem Chi sao luu lan dau (khi chua co ClientSdk_orig.dll) de khong luu de len file goc.
if not exist "%X86DIR%\ClientSdk_orig.dll" (
  copy /y "%X86DIR%\ClientSdk.dll" "%X86DIR%\ClientSdk_orig.dll" >nul
  if errorlevel 1 (
    echo [LOI] Khong sao luu duoc x86\ClientSdk.dll. Thoat game / cap quyen ghi roi chay lai.
    pause
    exit /b 1
  )
  echo [OK] Da sao luu x86\ClientSdk.dll goc -^> x86\ClientSdk_orig.dll
) else (
  echo [LUU Y] Da co x86\ClientSdk_orig.dll tu truoc -^> giu nguyen ^(khong sao luu de^).
)
set "C_FAIL="
copy /y "%SRC_C%" "%X86DIR%\ClientSdk.dll" >nul
if errorlevel 1 set "C_FAIL=1"
if defined C_FAIL (
  echo [LOI] Khong chep duoc proxy x86\ClientSdk.dll. Neu Windows Defender chan, cho phep file roi chay lai.
  echo       Khoi phuc: chay uninstall_earlyhook_inv18.bat.
  pause
  exit /b 1
)
echo [OK] Da cai proxy x86\ClientSdk.dll ^(chuyen tiep sang ClientSdk_orig.dll^).
setx WC3INV18_EARLY_HOOK 1 >nul
> "%ROOT%\wc3_inv18\earlyhook_on.txt" echo x86\ClientSdk.dll + WC3INV18_EARLY_HOOK=1 do install_earlyhook_inv18.bat cai ^(WC3 Inv18 v8.49^). Go bang uninstall_earlyhook_inv18.bat.
echo [OK] Da dat bien moi truong WC3INV18_EARLY_HOOK=1 ^(cho tien trinh moi^).
echo.
echo   QUAN TRONG:
echo   - Dong het cua so dang mo roi mo lai game, de tien trinh moi nhan bien WC3INV18_EARLY_HOOK.
echo   - Trong tran: bat "Chon 24 unit" nhu thuong ^(F7 ^> Tien ich, hoac go -sel24^).
echo     Neu hook thanh cong, .text ghi duoc va chon 24 hoat dong tren Windows that.
echo   - Log hook: wc3_inv18\wc3_inv18_early.log ^(cac dong [early]^).
echo   - Log mod: x86\wc3_inv18.log ^(cac dong [sel]^).
echo   - Day la BAN THU NGHIEM. Neu game loi khi mo, chay uninstall_earlyhook_inv18.bat de tra lai nhu cu.
pause
exit /b 0
