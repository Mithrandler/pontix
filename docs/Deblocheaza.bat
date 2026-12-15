@echo off
rem Deblocheaza fisierele Pontix descarcate de pe internet (Windows le marcheaza ca "blocate" si refuza sa le incarce).
echo Deblochez fisierele din: %~dp0
powershell -NoProfile -ExecutionPolicy Bypass -Command "Get-ChildItem -LiteralPath '%~dp0' -Recurse -Force | Unblock-File"
echo.
echo Gata. Acum porneste Pontix.exe.
pause
