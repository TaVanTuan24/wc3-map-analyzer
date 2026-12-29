@echo off
rem WC3 INV18 v8.21 - mo Warcraft III 1.31.1 x86 qua Windows Explorer (giong double-click, game KHONG la tien trinh con cua launcher).
rem Neu co shortcut .lnk tro toi x86\Warcraft III.exe cua ban game nay (Desktop / Start Menu), launcher dung lai tham so cua shortcut do. wc3_inv18.dll KHONG nap o Main Menu / Custom Game:
rem chi nap ~2 giay sau khi tran bat dau (marker CustomMapData\wc3inv18_match.pld) va tu go ra khi het tran.
rem Log: wc3_inv18\wc3_inv18_attach.log (launcher), x86\wc3_inv18.log (DLL).
rem Khong dat DLL nao vao x86\ nen danh sach Custom Map van hien binh thuong.
cd /d "%~dp0"
if not exist "%~dp0wc3_inv18\wc3_inv18_attach.exe" (
  echo [LOI] Khong thay wc3_inv18\wc3_inv18_attach.exe. Hay chay install_inv18.bat truoc.
  pause
  exit /b 1
)
start "" /b "%~dp0wc3_inv18\wc3_inv18_attach.exe" --launch %*
