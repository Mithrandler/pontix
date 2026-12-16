@echo off
cd /d "%~dp0"
python -m pip install -r requirements.txt pyinstaller || goto :fail
set OPT=--onedir --icon assets\pontix.ico --add-data "web;web" --add-data "LICENSE;." --add-data "NOTICE;." --collect-all webview --collect-submodules pystray --hidden-import pystray._win32 --hidden-import truststore
python -m PyInstaller --noconfirm --noconsole --name Pontix %OPT% app.py || goto :fail
python -m PyInstaller --noconfirm --name PontixDebug %OPT% app.py || goto :fail
powershell -NoProfile -ExecutionPolicy Bypass -File make_zip.ps1 || goto :fail
echo.
echo GATA: dist\Pontix\Pontix.exe (folderul intreg), dist\PontixDebug\ si dist\Pontix.zip (fara Pontaj-date/Pontix-date)
pause
goto :eof
:fail
echo.
echo EROARE la build, vezi mesajele de mai sus.
pause
