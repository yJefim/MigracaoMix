@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo.
echo  === Migracao Mix - instalacao do agente local ===
echo.
echo  O Firebird instalado e de 32 bits (x86), entao o agente precisa
echo  rodar em Python 32 bits para carregar o fbclient.dll.
echo.

rem Procura um Python 32 bits pelo lancador "py".
py -3-32 -c "import struct,sys; assert struct.calcsize('P')==4; print(sys.version)" >nul 2>&1
if errorlevel 1 (
    echo  [ERRO] Python 32 bits nao encontrado.
    echo.
    echo  Instale o Python 3.12 "Windows installer (32-bit)" em:
    echo      https://www.python.org/downloads/windows/
    echo  Marque a opcao "Add python.exe to PATH" e rode este arquivo de novo.
    echo.
    pause
    exit /b 1
)

for /f "delims=" %%v in ('py -3-32 -c "import sys; print(sys.version.split()[0])"') do set PYVER=%%v
echo  Python 32 bits encontrado: %PYVER%

if not exist "agent\.venv\Scripts\python.exe" (
    echo  Criando ambiente virtual em agent\.venv ...
    py -3-32 -m venv "agent\.venv" || goto :erro
)

echo  Instalando dependencias ...
"agent\.venv\Scripts\python.exe" -m pip install --upgrade pip >nul || goto :erro
"agent\.venv\Scripts\python.exe" -m pip install -r "agent\requirements.txt" || goto :erro

echo.
echo  Instalacao concluida. Para usar, execute iniciar-agente.bat
echo.
pause
exit /b 0

:erro
echo.
echo  [ERRO] A instalacao falhou. Veja as mensagens acima.
pause
exit /b 1
