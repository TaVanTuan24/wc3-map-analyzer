@echo off
chcp 65001 >nul
setlocal EnableExtensions
cd /d "%~dp0"
echo ============================================================
echo   GO CAI DAT WC3 INV14 v8.36 - Kho phu + Balo + Ghep Do F8 + Ghim + Kho Unit + Auto-Cast + Cooldown/Mau/Phim tat
echo ============================================================
echo.
set "ROOT="
if exist "%CD%\x86\Warcraft III.exe" set "ROOT=%CD%"
if not defined ROOT if exist "%CD%\Warcraft III.exe" for %%I in ("%CD%\..") do set "ROOT=%%~fI"
if not defined ROOT (
  echo [LOI] Hay dat file nay trong thu muc goc Warcraft III ^(co thu muc x86\^) roi chay lai.
  pause
  exit /b 1
)
tasklist /fi "imagename eq Warcraft III.exe" 2>nul | find /i "Warcraft III.exe" >nul && (
  echo [LOI] Warcraft III dang chay. Hay thoat game roi chay lai.
  pause
  exit /b 1
)
rem --- v8.29: chi xoa x86\version.dll neu la ban tu dong nap cua mod (co wc3_inv18\autoload_on.txt); da go rieng bang uninstall_autoload thi giu nguyen version.dll da tra lai
if exist "%ROOT%\wc3_inv18\autoload_on.txt" (
  if exist "%ROOT%\x86\version.dll" del /f /q "%ROOT%\x86\version.dll" && echo [OK] Da xoa x86\version.dll
) else if exist "%ROOT%\x86\version.dll" (
  echo [OK] Giu nguyen x86\version.dll dang co ^(khong phai ban tu dong nap cua mod^)
)
if not exist "%ROOT%\x86\version.dll" if exist "%ROOT%\x86\version_backup_truoc_inv18.dll" move /y "%ROOT%\x86\version_backup_truoc_inv18.dll" "%ROOT%\x86\version.dll" >nul && echo [OK] Da tra lai x86\version.dll truoc khi cai
if exist "%ROOT%\x86\ClientSdk_orig.dll" (
  copy /y "%ROOT%\x86\ClientSdk_orig.dll" "%ROOT%\x86\ClientSdk.dll" >nul && del /f /q "%ROOT%\x86\ClientSdk_orig.dll" && echo [OK] Da khoi phuc x86\ClientSdk.dll goc
)
if exist "%ROOT%\wc3_inv18\wc3_hotkeys.ini" copy /y "%ROOT%\wc3_inv18\wc3_hotkeys.ini" "%ROOT%\wc3_hotkeys_backup.ini" >nul && echo [OK] Da sao luu phim tat -^> wc3_hotkeys_backup.ini
for %%F in (Play_WC3_Inv18.bat AutoAttach_WC3_Inv18.bat) do (
  if exist "%ROOT%\%%F" del /f /q "%ROOT%\%%F" && echo [OK] Da xoa %%F
)
if exist "%ROOT%\wc3_inv18\wc3_inv18_launch.lnk" del /f /q "%ROOT%\wc3_inv18\wc3_inv18_launch.lnk" && echo [OK] Da xoa wc3_inv18\wc3_inv18_launch.lnk (shortcut do launcher v8.21 tao)
if exist "%ROOT%\wc3_inv18" rd /s /q "%ROOT%\wc3_inv18" && echo [OK] Da xoa thu muc wc3_inv18\
if exist "%ROOT%\x86\wc3_inv18.log" del /f /q "%ROOT%\x86\wc3_inv18.log"
if exist "%ROOT%\Scripts\blizzard_backup_truoc_inv18.j" (
  copy /y "%ROOT%\Scripts\blizzard_backup_truoc_inv18.j" "%ROOT%\Scripts\blizzard.j" >nul
  echo [OK] Da tra lai Scripts\blizzard.j truoc khi cai mod
) else (
  echo [LUU Y] Khong co ban sao luu Scripts\blizzard_backup_truoc_inv18.j.
  echo         Scripts\blizzard.j cua mod van con ^(khong co DLL thi kho do phu tu an^).
)
echo.
echo [OK] Go cai dat xong. UI\wc3mm.* van giu lai vi Mod Menu dung chung.
echo      Documents\Warcraft III\CustomMapData\wc3mm_craft.pld ^(cong thuc ghep do da xuat^) cung duoc giu lai.
pause
