@echo off
chcp 65001 >nul
setlocal EnableExtensions
cd /d "%~dp0"
echo ============================================================
echo   CAI DAT WC3 INV14 v8.26 - Kho phu + Balo + Ghep Do F8 + Ghim + Kho Unit + Auto-Cast + Native Mau/Cooldown/Click (1.31.1 x86)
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
rem --- v8.26: x86\version.dll do install_autoload_inv18.bat cai (tuy chon) -> cap nhat; ban proxy cu khac -> xoa ---
if exist "%X86DIR%\version.dll" if exist "%ROOT%\wc3_inv18\autoload_on.txt" (
  if exist "%~dp0wc3_inv18\autoload\version.dll" copy /y "%~dp0wc3_inv18\autoload\version.dll" "%X86DIR%\version.dll" >nul
  echo [OK] Tu dong nap mod ^(x86\version.dll^) dang bat - da cap nhat len v8.26
  goto :after_version
)
if exist "%X86DIR%\version.dll" (
  del /f /q "%X86DIR%\version.dll"
  echo [OK] Da xoa x86\version.dll con sot lai tu ban cu
)
:after_version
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
  rem --- v8.14: goi da giai nen thang vao thu muc game -> wc3_hotkeys.ini cu co the da bi ghi de khi giai nen ---
  call :nativeini
) else (
  rem --- v8.13: giu nguyen wc3_hotkeys.ini nguoi dung da sua (ban mac dinh moi -> wc3_hotkeys.mac_dinh.ini) ---
  set "HK_KEEP="
  if exist "%DST_D%\wc3_hotkeys.ini" (
    copy /y "%DST_D%\wc3_hotkeys.ini" "%TEMP%\wc3_hotkeys_user_keep.ini" >nul && set "HK_KEEP=1"
  )
  xcopy /y /e /i "%SRC_D%" "%DST_D%" >nul
  if errorlevel 1 (echo [LOI] Khong chep duoc wc3_inv18\) else (echo [OK] Da chep wc3_inv18\wc3_inv18.dll, wc3_inv18_attach.exe va wc3_hotkeys.ini)
  if defined HK_KEEP (
    copy /y "%SRC_D%\wc3_hotkeys.ini" "%DST_D%\wc3_hotkeys.mac_dinh.ini" >nul
    copy /y "%TEMP%\wc3_hotkeys_user_keep.ini" "%DST_D%\wc3_hotkeys.ini" >nul
    del /f /q "%TEMP%\wc3_hotkeys_user_keep.ini" >nul 2>nul
    echo [OK] Giu nguyen wc3_inv18\wc3_hotkeys.ini cua ban - ban mac dinh moi: wc3_hotkeys.mac_dinh.ini
  )
  call :nativeini
)

rem --- v7.1: So Tay Ghep Do F8 - file cong thuc mau -> <Documents>\Warcraft III\CustomMapData\wc3mm_craft.pld ---
rem --- (WC3 1.31.1 doc Preloader tu Documents, ke ca khi OneDrive chuyen huong Documents) ---
rem --- CHI chep khi o do CHUA co wc3mm_craft.pld ---
set "CG_SRC=%~dp0mau_ghep_do\wc3mm_craft.pld"
set "DOCS="
for /f "usebackq delims=" %%D in (`powershell -NoProfile -Command "[Environment]::GetFolderPath('MyDocuments')"` 2^>nul) do if not defined DOCS set "DOCS=%%D"
call :trimdocs
if defined DOCS if not exist "%DOCS%\." set "DOCS="
if not defined DOCS if exist "%USERPROFILE%\OneDrive\Documents\Warcraft III\." set "DOCS=%USERPROFILE%\OneDrive\Documents"
if not defined DOCS set "DOCS=%USERPROFILE%\Documents"
call :trimdocs
set "CG_DIR=%DOCS%\Warcraft III\CustomMapData"
if not exist "%CG_DIR%\." mkdir "%CG_DIR%" >nul 2>nul
set "CG_DST=%CG_DIR%\wc3mm_craft.pld"
if not exist "%CG_DIR%\." (
  echo [CANH BAO] Khong tao duoc thu muc: %CG_DIR%
) else if exist "%CG_DST%" (
  echo [OK] Giu nguyen file cong thuc dang co: %CG_DST%
) else if exist "%CG_SRC%" (
  copy /y "%CG_SRC%" "%CG_DST%" >nul
  if exist "%CG_DST%" (echo [OK] Da chep file mau MocKiem vao: %CG_DST% - xuat map khac tu tool de thay) else (echo [CANH BAO] Khong chep duoc file mau vao: %CG_DST%)
) else (
  echo [LUU Y] Chua co %CG_DST%. Xuat tu tool: tab Ghep do - nut Xuat vao game F8
)
if exist "%ROOT%\CustomMapData\wc3mm_craft.pld" echo [LUU Y] %ROOT%\CustomMapData\wc3mm_craft.pld la vi tri cu - game doc tu Documents. Neu can, hay xuat lai tu tool.

rem --- Don dep file tham do Preloader cu (pldtest v1 / v2) ---
set "PCLEAN=0"
for %%D in ("%ROOT%" "%ROOT%\CustomMapData" "%ROOT%\save" "%X86DIR%" "%X86DIR%\CustomMapData" "%X86DIR%\save" "%USERPROFILE%\Documents\Warcraft III" "%USERPROFILE%\Documents\Warcraft III\CustomMapData" "%USERPROFILE%\Documents\Warcraft III\save" "%USERPROFILE%\OneDrive\Documents\Warcraft III" "%USERPROFILE%\OneDrive\Documents\Warcraft III\CustomMapData" "%USERPROFILE%\OneDrive\Documents\Warcraft III\save") do (
  for %%F in (wc3mm_craft_probe_root.pld wc3mm_craft_probe_cmd.pld wc3mm_craft_probe_save.pld wc3mm_test_abil.txt wc3mm_test_abil.pld wc3mm_test_exec.txt wc3mm_probe_out.txt) do (
    if exist "%%~D\%%F" del /f /q "%%~D\%%F" >nul 2>nul && set "PCLEAN=1"
  )
)
if exist "%ROOT%\pld_probe\" rd /s /q "%ROOT%\pld_probe" >nul 2>nul && set "PCLEAN=1"
for %%F in (PLDTEST_HUONG_DAN.txt PLDTEST2_HUONG_DAN.txt) do if exist "%ROOT%\%%F" del /f /q "%ROOT%\%%F" >nul 2>nul && set "PCLEAN=1"
if "%PCLEAN%"=="1" echo [OK] Da don cac file tham do Preloader cu - pldtest v1/v2

rem --- v8.19/v8.20: chep 2 file khoi dong tu dong nap DLL ra thu muc goc game ---
for %%F in (Play_WC3_Inv18.bat AutoAttach_WC3_Inv18.bat) do (
  if exist "%~dp0%%F" (
    for %%I in ("%~dp0%%F") do set "SRC_B=%%~fI"
    for %%I in ("%ROOT%\%%F") do set "DST_B=%%~fI"
    if /i "%SRC_B%"=="%DST_B%" (
      echo [OK] %%F da nam san trong thu muc goc game
    ) else (
      copy /y "%SRC_B%" "%ROOT%\%%F" >nul
      if exist "%ROOT%\%%F" (echo [OK] Da chep %%F vao thu muc goc game) else (echo [CANH BAO] Khong chep duoc %%F)
    )
  ) else (
    echo [CANH BAO] Thieu %%F trong goi
  )
)

reg add "HKCU\Software\Blizzard Entertainment\Warcraft III" /v "Allow Local Files" /t REG_DWORD /d 1 /f >nul
if errorlevel 1 (echo [CANH BAO] Khong dat duoc Allow Local Files. Hay tu dat = 1 trong regedit.) else (echo [OK] Da bat Allow Local Files = 1)

echo.
echo ============================================================
echo   CAI DAT XONG (v8.26 - tu dong nap DLL khi tran bat dau).
echo   TUY CHON MOI v8.26: chay install_autoload_inv18.bat de mod tu nap ngay khi mo game ^(x86\version.dll^),
echo           so mau native hien ngay tu dau tran. Go: uninstall_autoload_inv18.bat
echo   Cach 1: mo game bang Play_WC3_Inv18.bat trong thu muc goc game.
echo           Main Menu / Custom Game: KHONG co DLL. DLL tu nap ngay khi tran bat dau, het tran tu go ra.
echo   Cach 2: chay AutoAttach_WC3_Inv18.bat, roi mo Warcraft III.exe nhu binh thuong.
echo           De cua so AutoAttach chay trong luc choi.
echo   Cach 3 (thu cong, nhu ban cu): vao tran roi chay wc3_inv18\wc3_inv18_attach.exe.
echo   Tran sau tu nap lai, KHONG can bam F9. Log DLL: x86\wc3_inv18.log, log nap: wc3_inv18\wc3_inv18_attach.log
echo   Danh sach Custom Map van hien binh thuong vi khong co DLL nao trong x86\.
echo   Chon Hero: 8 o kho do phu hien ngang phia tren thong tin Hero.
echo   Phim tat / QuickCast: sua wc3_inv18\wc3_hotkeys.ini, F7 ^> Tien ich ^> Nap lai INI.
echo   v8.14 native: ClickMode=native trong wc3_hotkeys.ini; kiem tra x86\wc3_inv18.log dong "[native] resolve done".
echo   F8 hoac -ghep: So Tay Ghep Do ^(doc Documents\Warcraft III\CustomMapData\wc3mm_craft.pld^).
echo   Xem HUONG_DAN_CAI_DAT.txt. Go cai dat: uninstall_inv18.bat
echo ============================================================
pause

exit /b 0

:nativeini
rem --- v8.14: wc3_hotkeys.ini tu v8.13 (chua co [Native]) -> them muc [Native] mac dinh vao CUOI file, KHONG doi phim cua ban ---
if not defined DST_D exit /b 0
if not exist "%DST_D%\wc3_hotkeys.ini" exit /b 0
findstr /i /c:"[Native]" "%DST_D%\wc3_hotkeys.ini" >nul 2>nul
if errorlevel 1 (
  if not exist "%DST_D%\wc3_hotkeys.mac_dinh.ini" if exist "%SRC_D%\wc3_hotkeys.ini" copy /y "%SRC_D%\wc3_hotkeys.ini" "%DST_D%\wc3_hotkeys.mac_dinh.ini" >nul
  >>"%DST_D%\wc3_hotkeys.ini" echo.
  >>"%DST_D%\wc3_hotkeys.ini" echo [Native]
  >>"%DST_D%\wc3_hotkeys.ini" echo ; ===== v8.14: tinh nang native kieu Project_ts - tu dong them boi install_inv18.bat =====
  >>"%DST_D%\wc3_hotkeys.ini" echo HpText=1
  >>"%DST_D%\wc3_hotkeys.ini" echo CooldownText=1
  >>"%DST_D%\wc3_hotkeys.ini" echo HpFontSize=0.0095
  >>"%DST_D%\wc3_hotkeys.ini" echo HpOffsetY=0.0
  >>"%DST_D%\wc3_hotkeys.ini" echo HpPosition=center
  >>"%DST_D%\wc3_hotkeys.ini" echo HpColor=0xFFFFFFFF
  >>"%DST_D%\wc3_hotkeys.ini" echo CdFontSize=0.0155
  >>"%DST_D%\wc3_hotkeys.ini" echo CdColor=0xFFFFE040
  echo [OK] wc3_hotkeys.ini cua ban la ban v8.13 - da them muc [Native] mac dinh vao cuoi file, giu nguyen phim cua ban
)
findstr /i /r /c:"^ClickMode=1[ ]*$" /c:"^ClickMode=mouse" "%DST_D%\wc3_hotkeys.ini" >nul 2>nul
if not errorlevel 1 (
  echo [LUU Y] wc3_hotkeys.ini cua ban dang ClickMode=1 ^(mouse, cach cua v8.13^).
  echo         Muon click native kieu Project_ts: mo wc3_inv18\wc3_hotkeys.ini, doi thanh ClickMode=native
  echo         ^(mau mac dinh v8.14: wc3_inv18\wc3_hotkeys.mac_dinh.ini^).
)
exit /b 0

:trimdocs
if not defined DOCS exit /b 0
if "%DOCS:~-1%"==" " (set "DOCS=%DOCS:~0,-1%" & goto trimdocs)
if "%DOCS:~-1%"=="\" if not "%DOCS:~-2%"==":\" (set "DOCS=%DOCS:~0,-1%" & goto trimdocs)
exit /b 0
