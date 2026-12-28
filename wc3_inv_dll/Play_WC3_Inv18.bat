@echo off
rem WC3 INV18 v8.18 - mo Warcraft III 1.31.1 x86 va TU DONG nap wc3_inv18.dll ngay tu Main Menu.
rem Khong dat DLL nao vao x86\ nen danh sach Custom Map van hien binh thuong.
cd /d "%~dp0"
if not exist "%~dp0wc3_inv18\wc3_inv18_attach.exe" (
  echo [LOI] Khong thay wc3_inv18\wc3_inv18_attach.exe. Hay chay install_inv18.bat truoc.
  pause
  exit /b 1
)
start "" /b "%~dp0wc3_inv18\wc3_inv18_attach.exe" --launch %*
