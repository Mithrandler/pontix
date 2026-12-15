@echo off
cd /d "%~dp0"
echo Rulez cu consola ca sa vezi eroarea...
python app.py --dry-run
echo.
echo Cod iesire: %errorlevel%
pause
