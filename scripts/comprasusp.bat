@echo off
REM Atalho: roda o comprasusp com o ambiente instalado por instalar-windows.bat
call "%~dp0\..\.venv\Scripts\activate.bat"
if "%COMPRASUSP_CANAL%"=="" set COMPRASUSP_CANAL=msedge
comprasusp %*
