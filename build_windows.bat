@echo off
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0..\..\installer\build_rapid_main.ps1" -App com_port_mapper
exit /b %errorlevel%
