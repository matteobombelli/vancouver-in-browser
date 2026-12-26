@echo off
rem Opens the finished city in the browser. Close this window to stop it.
title Vancouver
cd /d "%~dp0"
set "NODE=node"
where node >nul 2>nul || set "NODE=D:\Apps\nodejs\node-v26.15.1-win-x64\node.exe"
"%NODE%" viewer\tools\host.mjs dist 5200 --open
if errorlevel 1 pause
