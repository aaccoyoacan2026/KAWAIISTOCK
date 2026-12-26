@echo off
cd /d "%~dp0"
echo Publicando Kawaii Stock en Firebase Hosting...
call firebase deploy --only hosting --project kawaiistock-646ac
echo.
echo Listo: https://kawaiistock-646ac.web.app
pause
