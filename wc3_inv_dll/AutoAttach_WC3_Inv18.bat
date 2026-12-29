@echo off
rem WC3 INV18 v8.20 - theo doi Warcraft III.exe; chi nap wc3_inv18.dll khi tran da bat dau (marker), DLL tu go ra khi het tran.
rem De cua so nay chay trong luc choi. Dong cua so nay de dung theo doi.
chcp 65001 >nul
cd /d "%~dp0"
if not exist "%~dp0wc3_inv18\wc3_inv18_attach.exe" (
  echo [LOI] Khong thay wc3_inv18\wc3_inv18_attach.exe. Hay chay install_inv18.bat truoc.
  pause
  exit /b 1
)
echo Dang theo doi Warcraft III.exe... Mo game binh thuong; DLL chi duoc nap khi tran da bat dau. Dong cua so nay de dung.
"%~dp0wc3_inv18\wc3_inv18_attach.exe" --watch
