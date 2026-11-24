@echo off
REM Instala o comprasusp no computador do PME (Windows).
REM Rode dando dois cliques ou no Prompt de Comando, dentro da pasta do repositorio.
cd /d "%~dp0\.."
where python >nul 2>nul || (echo Python nao encontrado. Instale o Python 3.11+ de python.org marcando "Add to PATH". & pause & exit /b 1)
if not exist .venv python -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -e .
REM O robo usa o Microsoft Edge ja instalado no Windows (nao precisa baixar navegador).
setx COMPRASUSP_CANAL msedge >nul
echo.
echo Pronto. Para usar, abra o Prompt nesta pasta e rode:
echo    scripts\comprasusp.bat --help
pause
