@echo off
rem GuitarLab za racunar: izgradi frontend kad treba i pokreni program (127.0.0.1:47800).
cd /d "%~dp0"
rem Nalog i objava idu na produkciju; za lokalni test servera postavi GUITARLAB_SERVER i GUITARLAB_WEB prije pokretanja.
if not defined GUITARLAB_SERVER set "GUITARLAB_SERVER=https://guitarlab-production.up.railway.app"
if not defined GUITARLAB_WEB set "GUITARLAB_WEB=https://guitarlab-6en.pages.dev"
if not exist app\package.json goto run
powershell -NoProfile -Command "$d='app\dist\index.html'; if (-not (Test-Path $d)) { exit 1 }; $t=(Get-Item $d).LastWriteTime; if (Get-ChildItem app\src,app\index.html,app\package.json -Recurse -File | Where-Object { $_.LastWriteTime -gt $t }) { exit 1 }; exit 0"
if not errorlevel 1 goto run
pushd app
if not exist node_modules call npm install || goto fail
call npm run build || goto fail
popd
:run
".venv\Scripts\python.exe" -m desktop %*
goto :eof
:fail
popd
echo Gradnja frontenda nije uspjela.
pause
