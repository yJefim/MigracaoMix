@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

if not exist "agent\.venv\Scripts\python.exe" (
    echo  O agente ainda nao foi instalado. Execute instalar.bat primeiro.
    pause
    exit /b 1
)

if not exist "frontend\dist\index.html" (
    echo  [AVISO] A interface nao foi encontrada em frontend\dist.
    echo  O agente vai iniciar, mas o navegador nao abrira a interface.
    echo.
)

echo.
echo  Migracao Mix - agente local
echo  O navegador abre sozinho. Para encerrar, feche esta janela ou pressione Ctrl+C.
echo.

cd agent
".venv\Scripts\python.exe" -m app
pause
