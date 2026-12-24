@echo off
chcp 65001 >nul
setlocal EnableExtensions
cd /d "%~dp0"
echo ============================================================
echo   CAI DAT WC3 INV14 - Kho do phu 8 o cho Hero (1.31.1 x86)
echo   DLL nap tu ben ngoai (attach), KHONG dat DLL nao vao x86\
echo ============================================================
echo.

set "ROOT="
if exist "%CD%\x86\Warcraft III.exe" set "ROOT=%CD%"
if not defined ROOT if exist "%CD%\Warcraft III.exe" if exist "%CD%\ClientSdk.dll" (
  for %%I in ("%CD%\..") do set "ROOT=%%~fI"
  set "X86DIR=%CD%"
)
if not defined ROOT (
  echo [LOI] Khong thay Warcraft III trong thu muc nay.
  echo       Hay giai nen TOAN BO goi vao thu muc goc Warcraft III 1.31.1
  echo       ^(thu muc co thu muc con x86\ chua "Warcraft III.exe"^), roi chay lai install_inv18.bat.
  echo.
  pause
  exit /b 1
)
if not defined X86DIR set "X86DIR=%ROOT%\x86"
echo Thu muc goc game : %ROOT%
echo Thu muc x86      : %X86DIR%
echo.

tasklist /fi "imagename eq Warcraft III.exe" 2>nul | find /i "Warcraft III.exe" >nul && (
  echo [LOI] Warcraft III dang chay. Hay thoat game roi chay lai.
  pause
  exit /b 1
)

if not exist "%~dp0wc3_inv18\wc3_inv18.dll" (
  echo [LOI] Thieu file wc3_inv18\wc3_inv18.dll trong goi.
  pause
  exit /b 1
)

rem --- Don dep DLL proxy cu trong x86\ (nguyen nhan mat danh sach map Custom Game) ---
if exist "%X86DIR%\version.dll" (
  del /f /q "%X86DIR%\version.dll"
  echo [OK] Da xoa x86\version.dll con sot lai tu ban cu
)
if exist "%X86DIR%\ClientSdk_orig.dll" (
  copy /y "%X86DIR%\ClientSdk_orig.dll" "%X86DIR%\ClientSdk.dll" >nul
  if errorlevel 1 (
    echo [CANH BAO] Khong khoi phuc duoc ClientSdk.dll goc. Hay tu chep ClientSdk_orig.dll thanh ClientSdk.dll.
  ) else (
    del /f /q "%X86DIR%\ClientSdk_orig.dll"
    echo [OK] Da khoi phuc x86\ClientSdk.dll goc ^(ban proxy cu^)
  )
)

rem --- Sao luu blizzard.j cu (neu co) ---
if not exist "%ROOT%\Scripts" mkdir "%ROOT%\Scripts"
if exist "%ROOT%\Scripts\blizzard.j" (
  if not exist "%ROOT%\Scripts\blizzard_backup_truoc_inv18.j" (
    copy /y "%ROOT%\Scripts\blizzard.j" "%ROOT%\Scripts\blizzard_backup_truoc_inv18.j" >nul
    echo [OK] Da sao luu Scripts\blizzard.j cu -^> Scripts\blizzard_backup_truoc_inv18.j
  )
)
for %%I in ("%~dp0Scripts") do set "SRC_S=%%~fI"
for %%I in ("%ROOT%\Scripts") do set "DST_S=%%~fI"
if /i "%SRC_S%"=="%DST_S%" (
  echo [OK] Scripts\blizzard.j da nam san trong thu muc game
) else (
  xcopy /y /e /i "%SRC_S%" "%DST_S%" >nul
  if errorlevel 1 (echo [LOI] Khong chep duoc Scripts\) else (echo [OK] Da chep Scripts\blizzard.j)
)
for %%I in ("%~dp0UI") do set "SRC_U=%%~fI"
for %%I in ("%ROOT%\UI") do set "DST_U=%%~fI"
if /i "%SRC_U%"=="%DST_U%" (
  echo [OK] UI\wc3mm.* da nam san trong thu muc game
) else (
  xcopy /y /e /i "%SRC_U%" "%DST_U%" >nul
  if errorlevel 1 (echo [LOI] Khong chep duoc UI\) else (echo [OK] Da chep UI\wc3mm.toc, wc3mm.fdf, UI\wc3mm\*.tga)
)
for %%I in ("%~dp0wc3_inv18") do set "SRC_D=%%~fI"
for %%I in ("%ROOT%\wc3_inv18") do set "DST_D=%%~fI"
if /i "%SRC_D%"=="%DST_D%" (
  echo [OK] wc3_inv18\ da nam san trong thu muc game
) else (
  xcopy /y /e /i "%SRC_D%" "%DST_D%" >nul
  if errorlevel 1 (echo [LOI] Khong chep duoc wc3_inv18\) else (echo [OK] Da chep wc3_inv18\wc3_inv18.dll va wc3_inv18_attach.exe)
)

reg add "HKCU\Software\Blizzard Entertainment\Warcraft III" /v "Allow Local Files" /t REG_DWORD /d 1 /f >nul
if errorlevel 1 (echo [CANH BAO] Khong dat duoc Allow Local Files. Hay tu dat = 1 trong regedit.) else (echo [OK] Da bat Allow Local Files = 1)

echo.
echo ============================================================
echo   CAI DAT XONG. Mo game bang ban 32-bit (x86), vao Custom Game,
echo   bat dau tran, roi chay wc3_inv18\wc3_inv18_attach.exe.
echo   Chon Hero: 8 o kho do phu hien ngang phia tren thong tin Hero.
echo   Xem HUONG_DAN_CAI_DAT.txt. Go cai dat: uninstall_inv18.bat
echo ============================================================
pause
